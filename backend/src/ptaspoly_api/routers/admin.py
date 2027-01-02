"""Admin panel (issue #33): look after the platform without touching the database by hand.

Only for accounts with ``is_admin``. Minimal, respectful metrics (counts, no tracking). Every
action is written to ``security_events``.

Games (#116): every game can be looked at as a spectator (board, money, history) and the stuck
ones can be passed, ended or archived. The chat is never shown: it belongs to the players.

Reports (#130): the queue of reports. Only a reported message is shown (as it was when reported);
it can be hidden for everyone, and a reported account disabled.

The mailbox (v3): what people write to the administration, to answer it once or archive it.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session, selectinload

from ptaspoly_engine import Dice, net_worth

from ..db import get_db, utcnow
from ..deps import get_dice
from ..models import (
    COUNTS,
    RUNNING,
    AccessRequest,
    Game,
    GameEvent,
    GameParticipant,
    Invitation,
    Notification,
    PushSubscription,
    SecurityEvent,
    User,
)
from ..security import get_current_user, log_security_event, revoke_sessions
from ..services import access, retention, signup
from ..services import feedback as feedback_svc
from ..services import games as svc
from ..services import pause as pause_svc
from ..services import reports as reports_svc
from ..services import two_factor as tf
from ..services.accounts import confirm_address
from ..services.game_stats import game_stats
from ..services.games import error
from ..settings import get_settings
from .background import dispatch_now
from .games import events_page
from .invitations import serialize_invitation

router = APIRouter(prefix="/admin", tags=["admin"])


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise error("forbidden", status.HTTP_403_FORBIDDEN)
    if tf.admin_needs_it(user):  # mandatory for the administration (#129)
        raise error("two_factor_required", status.HTTP_403_FORBIDDEN)
    return user


def _count(db: Session, stmt) -> int:
    return int(db.scalar(stmt) or 0)


@router.get("/overview")
def overview(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    now = utcnow()
    week, day = now - timedelta(days=7), now - timedelta(days=1)
    try:
        migration = db.scalar(text("SELECT version_num FROM alembic_version"))
    except Exception:  # noqa: BLE001 - a fresh test database has no alembic table
        db.rollback()
        migration = None
    last = _last_event_at()
    stuck = _filtered(select(Game.name), "stuck", last, now)
    games = dict(db.execute(select(Game.status, func.count()).where(COUNTS).group_by(Game.status)).all())
    return {
        "version": get_settings().version,
        "migration": migration,
        "users": {
            "total": _count(db, select(func.count()).select_from(User)),
            "verified": _count(db, select(func.count()).select_from(User).where(User.email_verified_at.is_not(None))),
            "active_7d": _count(db, select(func.count()).select_from(User).where(User.last_seen_at >= week)),
            "new_7d": _count(db, select(func.count()).select_from(User).where(User.created_at >= week)),
            "disabled": _count(db, select(func.count()).select_from(User).where(User.disabled_at.is_not(None))),
        },
        "games": {k: int(games.get(k, 0)) for k in ("lobby", "active", "finished", "abandoned")},
        "access_requests": {"pending": access.pending_count(db)},
        "reports": {"open": reports_svc.open_count(db)},
        "feedback": {"open": feedback_svc.open_count(db)},
        # where the notices of those three reach whoever is looking: nowhere at all is worth saying
        "notices_to_you": {
            "push": get_settings().push_enabled and bool(
                _count(db, select(func.count()).select_from(PushSubscription).where(PushSubscription.user_id == admin.id))),
            "email": get_settings().email_enabled and admin.email_verified_at is not None,
        },
        # what the «stuck» filter shows: turns nobody played on time and games idle for days
        "stuck_games": {
            "count": _count(db, _filtered(select(func.count()).select_from(Game), "stuck", last, now)),
            "first": db.scalar(stuck.order_by(Game.turn_deadline.asc(), Game.id.desc()).limit(1)),
        },
        # the worker plays expired turns and sends notifications: if these pile up, it is not running
        "worker": {
            "overdue_turns": _count(db, select(func.count()).select_from(Game).where(
                RUNNING, Game.turn_deadline < now - timedelta(minutes=10))),
            "stuck_notifications": _count(db, select(func.count()).select_from(Notification).where(
                Notification.status == "pending", Notification.next_attempt_at < now - timedelta(minutes=10))),
            "last_notification_sent_at": (lambda d: d.isoformat() if d else None)(
                db.scalar(select(func.max(Notification.sent_at)))),
        },
        "last_24h": {
            "failed_notifications": _count(db, select(func.count()).select_from(Notification).where(
                Notification.status == "failed", Notification.created_at >= day)),
            "failed_logins": _count(db, select(func.count()).select_from(SecurityEvent).where(
                SecurityEvent.kind == "login_failed", SecurityEvent.created_at >= day)),
        },
    }


USERS_PAGE = 50
USER_FILTERS = {
    "all": (),
    "unconfirmed": (User.email_verified_at.is_(None),),
    "disabled": (User.disabled_at.is_not(None),),
}


def _looked_for(q: str) -> tuple:
    """Who a search finds: «@nick» only by nick; anything else by name, nick or address."""
    q = q.strip()
    if q.startswith("@") and len(q) > 1:
        return (User.username.istartswith(q[1:], autoescape=True),)
    if not q:
        return ()
    return (or_(*(c.icontains(q, autoescape=True) for c in (User.display_name, User.username, User.email))),)


@router.get("/users")
def users(q: str = Query(default="", max_length=100), admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """The list the app read before v3.0; it goes in the version after it."""
    return _user_rows(db, db.scalars(
        select(User).where(*_looked_for(q)).order_by(User.created_at.desc(), User.id.desc()).limit(100)).all())


@router.get("/accounts")
def accounts(
    q: str = Query(default="", max_length=100),
    which: str = Query(default="all", alias="filter", pattern="^(all|unconfirmed|disabled)$"),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=USERS_PAGE, ge=1, le=500),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """The accounts, newest first, a page at a time, and how many there are in each filter."""
    found = _looked_for(q)
    counts = {k: _count(db, select(func.count()).select_from(User).where(*found, *f)) for k, f in USER_FILTERS.items()}
    rows = db.scalars(select(User).where(*found, *USER_FILTERS[which])
                      .order_by(User.created_at.desc(), User.id.desc()).offset(offset).limit(limit)).all()
    return {"counts": counts, "users": _user_rows(db, rows), "more": offset + len(rows) < counts[which]}


def _user_rows(db: Session, rows) -> list[dict]:
    seats = dict(db.execute(
        select(GameParticipant.user_id, func.count()).where(GameParticipant.user_id.in_([u.id for u in rows]))
        .group_by(GameParticipant.user_id)
    ).all()) if rows else {}
    return [
        {
            "id": u.id, "display_name": u.display_name, "username": u.username, "email": u.email, "is_admin": u.is_admin,
            "verified": u.email_verified_at is not None, "disabled": u.disabled_at is not None,
            "two_factor": u.totp_enabled_at is not None, "house": u.house,
            "created_at": u.created_at.isoformat(), "last_seen_at": u.last_seen_at.isoformat() if u.last_seen_at else None,
            "games": int(seats.get(u.id, 0)),
        }
        for u in rows
    ]


def _target(db: Session, admin: User, user_id: int) -> User:
    target = db.get(User, user_id)
    if target is None:
        raise error("not_found", status.HTTP_404_NOT_FOUND)
    if target.id == admin.id or target.is_admin:
        raise error("cannot_disable_admin")
    return target


@router.post("/users/{user_id}/disable", status_code=status.HTTP_204_NO_CONTENT)
def disable(user_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Extreme cases only: the account cannot sign in and every session is closed. Its games go on
    (its turns play themselves when they time out). Open reports about it are resolved."""
    target = _target(db, admin, user_id)
    target.disabled_at = utcnow()
    revoke_sessions(db, target.id)
    reports_svc.close_open_about(db, admin, "account_disabled", user_id=target.id)
    log_security_event(db, request, "admin_disabled_user", target.id, detail=f"by:{admin.id}")
    db.commit()


@router.post("/users/{user_id}/enable", status_code=status.HTTP_204_NO_CONTENT)
def enable(user_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    target = _target(db, admin, user_id)
    target.disabled_at = None
    log_security_event(db, request, "admin_enabled_user", target.id, detail=f"by:{admin.id}")
    db.commit()


@router.post("/users/{user_id}/confirm-email", status_code=status.HTTP_204_NO_CONTENT)
def confirm_email(user_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """The message does not reach them, and they have said by other means that the address is theirs."""
    target = db.get(User, user_id)
    if target is None:
        raise error("not_found", status.HTTP_404_NOT_FOUND)
    if target.email_verified_at is None:
        confirm_address(db, target)
        log_security_event(db, request, "admin_confirmed_email", target.id, detail=f"by:{admin.id}")
        db.commit()


class HouseIn(BaseModel):
    on: bool


@router.put("/users/{user_id}/house", status_code=status.HTTP_204_NO_CONTENT)
def mark_house(user_id: int, body: HouseIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """«De la casa»: somebody special for who runs this. Only a ribbon on their profile; anybody can have
    it, the administration too. Whether they show it is theirs to say, and giving it again does not change that."""
    target = db.get(User, user_id)
    if target is None:
        raise error("not_found", status.HTTP_404_NOT_FOUND)
    if target.house != body.on:
        target.house = body.on
        log_security_event(db, request, "admin_house_on" if body.on else "admin_house_off", target.id, detail=f"by:{admin.id}")
        db.commit()


@router.post("/users/{user_id}/two-factor-reset", status_code=status.HTTP_204_NO_CONTENT)
def reset_two_factor(user_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Someone lost their phone and their recovery codes (#129): two-step verification off."""
    target = db.get(User, user_id)
    if target is None:
        raise error("not_found", status.HTTP_404_NOT_FOUND)
    tf.switch_off(db, target)
    log_security_event(db, request, "admin_reset_two_factor", admin.id, detail=f"user:{target.id}")
    db.commit()


@router.get("/invitations")
def invitations(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Invitation).order_by(Invitation.created_at.desc(), Invitation.id.desc()).limit(50)).all()
    names = dict(db.execute(select(User.id, User.display_name).where(
        User.id.in_([i.created_by for i in rows if i.created_by]))).all()) if rows else {}
    return [{**serialize_invitation(i, db), "created_by": names.get(i.created_by), "created_at": i.created_at.isoformat()}
            for i in rows]


@router.delete("/invitations/{code}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_invitation(code: str, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """The link stops working. The row stays: who came in with it is part of the record."""
    inv = db.scalar(select(Invitation).where(Invitation.code == code.strip().upper()).with_for_update())
    if inv is None:
        raise error("invalid_invitation", status.HTTP_404_NOT_FOUND)
    if inv.expires_at > utcnow():
        inv.expires_at = utcnow()
        log_security_event(db, request, "admin_cancelled_invitation", admin.id, detail=f"invitation:{inv.id}")
        db.commit()


# ------------------------------------------------------------------ the mailbox (v3)


@router.get("/feedback")
def feedback(
    which: str = Query(default="open", alias="status", pattern="^(open|answered|archived|all)$"),
    offset: int = Query(default=0, ge=0),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """The messages with that status (open ones oldest first) and how many there are of each."""
    return feedback_svc.listing(db, which, offset)


class AnswerIn(BaseModel):
    text: str = Field(min_length=1, max_length=feedback_svc.MAX_TEXT)


@router.post("/feedback/{message_id}/reply")
def answer_feedback(message_id: int, body: AnswerIn, request: Request,
                    admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Once. Whoever wrote it gets a notice, and is not told who answered."""
    message = feedback_svc.answer(db, admin, message_id, body.text)
    log_security_event(db, request, "admin_answered_feedback", admin.id, detail=f"feedback:{message.id}")
    db.commit()
    return feedback_svc.serialize(db, message)


@router.post("/feedback/{message_id}/archive")
def archive_feedback(message_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Read, nothing to answer. Nobody is told."""
    message = feedback_svc.archive(db, admin, message_id)
    log_security_event(db, request, "admin_archived_feedback", admin.id, detail=f"feedback:{message.id}")
    db.commit()
    return feedback_svc.serialize(db, message)


# ------------------------------------------------------------------ reports (#130)


@router.get("/reports")
def reports(
    which: str = Query(default="open", alias="status", pattern="^(open|resolved|dismissed|all)$"),
    offset: int = Query(default=0, ge=0),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """The reports with that status (open ones oldest first) and how many there are of each."""
    return reports_svc.listing(db, admin, which, offset)


class ResolveIn(BaseModel):
    action: Literal["none", "message_hidden", "account_disabled", "warned", "other"] = "none"


@router.post("/reports/{report_id}/resolve")
def resolve_report(report_id: int, request: Request, body: ResolveIn | None = None,
                   admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Done: say what was done about it (hiding a message or disabling an account resolve it too)."""
    report = reports_svc.get_report(db, report_id)
    action = (body or ResolveIn()).action
    reports_svc.close(report, admin, "resolved", action)
    log_security_event(db, request, "admin_resolved_report", admin.id, detail=f"report:{report.id}:{action}")
    db.commit()
    return reports_svc.serialize(db, report, admin)


@router.post("/reports/{report_id}/dismiss")
def dismiss_report(report_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Nothing to do about it. Nobody is told."""
    report = reports_svc.get_report(db, report_id)
    reports_svc.close(report, admin, "dismissed", None)
    log_security_event(db, request, "admin_dismissed_report", admin.id, detail=f"report:{report.id}")
    db.commit()
    return reports_svc.serialize(db, report, admin)


@router.post("/messages/{message_id}/hide", status_code=status.HTTP_204_NO_CONTENT)
def hide_message(message_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """A wall message nobody sees any more (it shows as removed). Its open reports are resolved."""
    message = reports_svc.get_message(db, message_id)
    reports_svc.hide_message(db, admin, message)
    log_security_event(db, request, "admin_hid_message", admin.id, detail=f"message:{message.id}")
    db.commit()


@router.get("/messages/{message_id}/image")
def reported_image(message_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """The picture of a reported message (#253), to judge the report. Only reported ones."""
    picture = reports_svc.reported_image(db, message_id)
    return Response(content=picture.data, media_type=picture.content_type,
                    headers={"Cache-Control": "private, no-store", "Content-Disposition": "inline"})


@router.delete("/messages/{message_id}/image", status_code=status.HTTP_204_NO_CONTENT)
def delete_image(message_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Erase the picture of a message for good; the message is hidden too and its reports resolved."""
    message = reports_svc.get_message(db, message_id)
    reports_svc.delete_image(db, admin, message)
    log_security_event(db, request, "admin_deleted_image", admin.id, detail=f"message:{message.id}")
    db.commit()


@router.post("/messages/{message_id}/unhide", status_code=status.HTTP_204_NO_CONTENT)
def unhide_message(message_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Undo a hide made by mistake."""
    message = reports_svc.get_message(db, message_id)
    reports_svc.unhide_message(db, message)
    log_security_event(db, request, "admin_unhid_message", admin.id, detail=f"message:{message.id}")
    db.commit()


# ------------------------------------------------------------------ waiting list (#27)


@router.get("/access-requests")
def access_requests(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Confirmed requests waiting for an answer (oldest first) and the last decided ones."""
    pending = db.scalars(select(AccessRequest).where(AccessRequest.status == "pending")
                         .order_by(AccessRequest.confirmed_at, AccessRequest.id)).all()
    decided = db.scalars(select(AccessRequest).where(AccessRequest.status.in_(("approved", "declined")))
                         .order_by(AccessRequest.decided_at.desc(), AccessRequest.id.desc()).limit(30)).all()
    ids = [r.invitation_id for r in decided if r.invitation_id]
    invs = {i.id: i for i in db.scalars(select(Invitation).where(Invitation.id.in_(ids)))} if ids else {}
    return {
        "pending": [access.serialize(r) for r in pending],
        "decided": [access.serialize(r, invs.get(r.invitation_id or 0)) for r in decided],
    }


class RegistrationIn(BaseModel):
    open: bool


@router.get("/registration")
def registration(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """The door (v3): whether anybody can sign up, and the accounts created in the last 24 hours."""
    return signup.serialize(db)


@router.put("/registration")
def set_registration(
    body: RegistrationIn, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)
):
    if body.open != signup.is_open(db):
        signup.set_open(db, body.open)
        log_security_event(db, request, "admin_registration", admin.id, detail="open" if body.open else "closed")
        db.commit()
    return signup.serialize(db)


def _access_request(db: Session, request_id: int) -> AccessRequest:
    req = db.scalar(select(AccessRequest).where(AccessRequest.id == request_id).with_for_update())
    if req is None or req.status == "unconfirmed":
        raise error("not_found", status.HTTP_404_NOT_FOUND)
    return req


@router.post("/access-requests/{request_id}/approve")
def approve_access(
    request_id: int, request: Request, background: BackgroundTasks,
    admin: User = Depends(require_admin), db: Session = Depends(get_db),
):
    """Let someone in: a one-use invitation for 14 days, sent to them by e-mail. A declined request
    can still be let in later (a mistake is easy to undo); one already let in cannot twice."""
    req = _access_request(db, request_id)
    if req.status == "approved":
        raise error("already_decided", status.HTTP_409_CONFLICT)
    access.approve(db, req, admin)
    log_security_event(db, request, "admin_approved_access", admin.id, detail=f"access:{req.id}")
    db.commit()
    background.add_task(dispatch_now)
    return access.serialize(req)


@router.post("/access-requests/{request_id}/decline")
def decline_access(request_id: int, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Silent: the person is not told."""
    req = _access_request(db, request_id)
    if req.status != "pending":
        raise error("already_decided", status.HTTP_409_CONFLICT)
    access.decline(req, admin)
    log_security_event(db, request, "admin_declined_access", admin.id, detail=f"access:{req.id}")
    db.commit()
    return access.serialize(req)


# ------------------------------------------------------------------ games (#116)

OVERDUE = timedelta(minutes=10)  # the worker plays expired turns within a minute: 10 means it did not
IDLE = timedelta(days=3)  # nothing played in a running game for this long
GAME_FILTERS = ("active", "stuck", "lobby", "finished", "abandoned", "archived")
GAMES_PAGE = 50


def _last_event_at():
    """When something last happened in each game: its last event, looked up game by game (the index on
    game_id and seq gives it at once) instead of going through the whole history of every game."""
    return (
        select(GameEvent.created_at).where(GameEvent.game_id == Game.id)
        .order_by(GameEvent.seq.desc()).limit(1).correlate(Game).scalar_subquery()
    )


def _stuck(last, now: datetime):
    return RUNNING & Game.archived_at.is_(None) & (
        (Game.turn_deadline < now - OVERDUE) | (func.coalesce(last, Game.started_at) < now - IDLE)
    )


def _filtered(stmt, which: str, last, now: datetime):
    stmt = stmt.where(COUNTS)  # practice games are nobody else's business, and nobody waits in them
    if which == "archived":
        return stmt.where(Game.archived_at.is_not(None))
    if which == "stuck":
        return stmt.where(_stuck(last, now))
    return stmt.where(Game.status == which, Game.archived_at.is_(None))


def _admin_row(g: Game, last_at: datetime | None, admin: User, now: datetime) -> dict:
    current = next((p for p in g.participants if p.id == g.current_participant_id), None)
    winner = next((p for p in g.participants if p.id == g.winner_participant_id), None)
    activity = last_at or g.started_at or g.created_at
    stuck = None
    if g.status == "active" and g.archived_at is None and g.paused_at is None:
        if g.turn_deadline and g.turn_deadline < now - OVERDUE:
            stuck = "overdue"
        elif activity < now - IDLE:
            stuck = "idle"
    colors = svc.player_colors(g)
    return {
        "id": g.public_id,
        "name": g.name,
        "status": g.status,
        "board_colors": [grp.get("color") for grp in (g.board_snapshot or {}).get("groups", [])][:8],
        "board_emblem": svc.board_emblem(g),
        "players": [
            {"name": svc.display_name(p, admin.locale), "piece": p.piece, "status": p.status,
             "color": colors.get(p.id) or "#8a8178", "bot": p.is_bot}
            for p in g.participants
        ],
        "round": (g.state or {}).get("round"),
        "turn_number": g.turn_number,
        "current_player": svc.display_name(current, admin.locale) if current else None,
        "turn_deadline": g.turn_deadline.isoformat() if g.turn_deadline and not g.paused_at else None,
        "paused_at": g.paused_at.isoformat() if g.paused_at else None,
        # nobody is playing it: the bank plays for every person still in
        "all_autopilot": g.status == "active" and all(
            p.autopilot for p in g.participants if p.user_id and p.status in ("active", "dormant")),
        "created_at": g.created_at.isoformat(),
        "finished_at": g.finished_at.isoformat() if g.finished_at else None,
        "last_activity_at": activity.isoformat(),
        "archived_at": g.archived_at.isoformat() if g.archived_at else None,
        "winner": svc.display_name(winner, admin.locale) if winner else None,
        "stuck": stuck,
        "autopilot_after_timeout": bool((g.settings or {}).get("autopilot_after_timeout")),
    }


@router.get("/games")
def games(
    which: str = Query(default="active", alias="filter", pattern="^(" + "|".join(GAME_FILTERS) + ")$"),
    offset: int = Query(default=0, ge=0),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Every game, whoever plays it: one page of the chosen filter and how many each filter has."""
    now, last = utcnow(), _last_event_at()
    counts = {
        f: _count(db, _filtered(select(func.count()).select_from(Game), f, last, now))
        for f in GAME_FILTERS
    }
    order = {
        "active": (Game.turn_deadline.asc(),),
        "stuck": (Game.turn_deadline.asc(),),
        "lobby": (Game.created_at.desc(),),
        "finished": (Game.finished_at.desc(),),
        "abandoned": (Game.created_at.desc(),),
        "archived": (Game.archived_at.desc(),),
    }[which]
    rows = db.execute(
        _filtered(select(Game, last), which, last, now)
        .options(selectinload(Game.participants).selectinload(GameParticipant.user))
        .order_by(*order, Game.id.desc()).offset(offset).limit(GAMES_PAGE)
    ).all()
    return {
        "counts": counts,
        "games": [_admin_row(g, at, admin, now) for g, at in rows],
        "more": offset + len(rows) < counts[which],
    }


def _admin_game(db: Session, public_id: str, lock: bool = False) -> Game:
    return svc.get_game(db, public_id, lock=lock)


@router.get("/games/{public_id}")
def game(public_id: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Any game as a spectator: board, money, properties, open auctions (without amounts) and
    history. Never the chat, never trades, never anyone's own bids."""
    return svc.serialize_game(_admin_game(db, public_id), admin, include_board=True, db=db, spectator=True)


@router.get("/games/{public_id}/brief")
def game_brief(public_id: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """A game at a glance, for its row in the panel: what each player has, the richest first. Only
    what anyone at the table sees."""
    g = _admin_game(db, public_id)
    board, state = (svc.game_board(g), svc.game_state(g)) if g.state else (None, None)
    colors = svc.player_colors(g)
    players = []
    for p in g.participants:
        seat = next((s for s in state.players if s.id == p.engine_id), None) if state else None
        out = "left" if p.status == "left" else "bankrupt" if p.status == "bankrupt" or (seat and seat.bankrupt) else None
        owned = [state.properties[sid] for sid in state.owned_by(seat.id)] if seat else []
        players.append({
            "name": svc.display_name(p, admin.locale), "piece": p.piece, "color": colors.get(p.id) or "#8a8178",
            "bot": p.is_bot, "autopilot": p.autopilot and g.status == "active",
            "current": g.status == "active" and p.id == g.current_participant_id,
            "winner": p.id == g.winner_participant_id, "out": out,
            "cash": seat.cash if seat else None, "worth": net_worth(board, state, seat.id) if seat else None,
            "properties": len(owned), "mortgaged": sum(o.mortgaged for o in owned),
        })
    players.sort(key=lambda p: (not p["winner"], p["out"] is not None, -(p["worth"] or 0)))
    return {
        "board_name": (g.board_snapshot or {}).get("name"),
        "started_at": g.started_at.isoformat() if g.started_at else None,
        "auctions": sum(a.status == "open" for a in g.auctions),
        "players": players,
    }


@router.get("/games/{public_id}/stats")
def game_numbers(public_id: str, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return game_stats(db, _admin_game(db, public_id))


@router.get("/games/{public_id}/state")
def game_state(
    public_id: str,
    since: int | None = Query(default=None, ge=0),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    g = _admin_game(db, public_id)
    if since is not None and since == g.activity:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED)
    return svc.serialize_game(g, admin, db=db, spectator=True)


@router.get("/games/{public_id}/events")
def game_events(
    public_id: str,
    after: int = Query(default=0, ge=0),
    before: int | None = Query(default=None, ge=1),
    limit: int = Query(default=100, ge=1, le=500),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return events_page(db, _admin_game(db, public_id), after, before, limit)


def _done(db: Session, request: Request, admin: User, kind: str, g: Game) -> dict:
    log_security_event(db, request, kind, admin.id, detail=f"game:{g.public_id}")
    db.commit()
    return svc.serialize_game(g, admin, db=db, spectator=True)


@router.post("/games/{public_id}/pass-turn")
def pass_turn(
    public_id: str, request: Request, background: BackgroundTasks, admin: User = Depends(require_admin),
    db: Session = Depends(get_db), dice: Dice = Depends(get_dice),
):
    """The bank plays the current turn now, as when it expires (it counts as that player's timeout)."""
    g = _admin_game(db, public_id, lock=True)
    if g.status != "active":
        raise error("game_not_active", status.HTTP_409_CONFLICT)
    svc.not_paused(g)
    svc.timeout_turn(db, g, dice)
    background.add_task(dispatch_now)  # the next player's «your turn»
    return _done(db, request, admin, "admin_passed_turn", g)


@router.post("/games/{public_id}/end")
def end(
    public_id: str, request: Request, background: BackgroundTasks, admin: User = Depends(require_admin),
    db: Session = Depends(get_db), dice: Dice = Depends(get_dice),
):
    """End a running game now: the richest wins, as with the round limit, and everyone is told."""
    g = _admin_game(db, public_id, lock=True)
    if g.status != "active":
        raise error("game_not_active", status.HTTP_409_CONFLICT)
    svc.end_game(db, g, dice)
    background.add_task(dispatch_now)  # «the game is over» for everyone
    return _done(db, request, admin, "admin_ended_game", g)


@router.post("/games/{public_id}/pause")
def pause(public_id: str, request: Request, background: BackgroundTasks, admin: User = Depends(require_admin),
          db: Session = Depends(get_db)):
    """On hold: nothing moves in it until a player comes back (or the administration resumes it)."""
    g = _admin_game(db, public_id, lock=True)
    pause_svc.pause(db, g)
    background.add_task(dispatch_now)
    return _done(db, request, admin, "admin_paused_game", g)


@router.post("/games/{public_id}/resume")
def resume(public_id: str, request: Request, background: BackgroundTasks, admin: User = Depends(require_admin),
           db: Session = Depends(get_db)):
    g = _admin_game(db, public_id, lock=True)
    pause_svc.resume(db, g)
    background.add_task(dispatch_now)
    return _done(db, request, admin, "admin_resumed_game", g)


@router.post("/games/{public_id}/start")
def start(
    public_id: str, request: Request, background: BackgroundTasks, admin: User = Depends(require_admin),
    db: Session = Depends(get_db), dice: Dice = Depends(get_dice),
):
    """Start a room that waits, with who is in it, as its creator would."""
    g = _admin_game(db, public_id, lock=True)
    if g.archived_at is not None:
        raise error("game_not_active", status.HTTP_409_CONFLICT)
    svc.start_game(db, g, None, dice)
    background.add_task(dispatch_now)
    return _done(db, request, admin, "admin_started_game", g)


@router.delete("/games/{public_id}", status_code=status.HTTP_204_NO_CONTENT)
def close_room(public_id: str, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Close a room that has not started: it is gone, as when the last person leaves it."""
    g = _admin_game(db, public_id, lock=True)
    if g.status != "lobby":
        raise error("game_already_started", status.HTTP_409_CONFLICT)
    log_security_event(db, request, "admin_closed_room", admin.id, detail=f"game:{g.public_id}")
    retention.delete_games(db, [g.id])
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/games/autopilot-after-timeout")
def autopilot_after_timeout_everywhere(request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Every running game started before v2.20.0 gets «a turn that runs out puts you on autopilot»
    (new games have it already). Each one says so in its history."""
    rows = db.scalars(select(Game).where(Game.status == "active", Game.archived_at.is_(None)).with_for_update()).all()
    changed = sum(1 for g in rows if svc.enable_autopilot_after_timeout(db, g))
    log_security_event(db, request, "admin_autopilot_rule", admin.id, detail=f"games:{changed}")
    db.commit()
    return {"changed": changed}


@router.post("/games/{public_id}/autopilot-after-timeout")
def autopilot_after_timeout(public_id: str, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """The same, for one running game."""
    g = _admin_game(db, public_id, lock=True)
    if g.status != "active":
        raise error("game_not_active", status.HTTP_409_CONFLICT)
    svc.enable_autopilot_after_timeout(db, g)
    return _done(db, request, admin, "admin_autopilot_rule", g)


@router.post("/games/{public_id}/archive")
def archive(public_id: str, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Out of everyone's lists. A running game has to be ended first; a lobby is given up."""
    g = _admin_game(db, public_id, lock=True)
    if g.status == "active":
        raise error("end_it_first", status.HTTP_409_CONFLICT)
    if g.archived_at is None:
        if g.status == "lobby":
            g.status = "abandoned"
        g.archived_at = utcnow()
        svc.bump_activity(db, g)
    return _done(db, request, admin, "admin_archived_game", g)


@router.post("/games/{public_id}/unarchive")
def unarchive(public_id: str, request: Request, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    g = _admin_game(db, public_id, lock=True)
    if g.archived_at is not None:
        g.archived_at = None
        svc.bump_activity(db, g)
    return _done(db, request, admin, "admin_unarchived_game", g)
