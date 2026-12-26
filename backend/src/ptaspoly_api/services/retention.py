"""Data retention (issue #36): keep only what is needed, for as long as the privacy policy says.

Run by the worker every few hours. Every rule is a plain DELETE/UPDATE, safe to repeat. Finished
games are never touched: they are the players' history (deleting an account anonymises its seats).
The periods are settings (PTASPOLY_RETENTION_*) and are shown in config/legal/*/privacy.md.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import delete, exists, or_, select, update
from sqlalchemy.orm import Session

from ..db import utcnow
from ..models import (
    AccessRequest,
    Achievement,
    AuctionBid,
    AuctionRow,
    EmailToken,
    Feedback,
    Game,
    GameEvent,
    GameFeats,
    GameMessage,
    GameMessageImage,
    GameParticipant,
    Invitation,
    InvitationUse,
    LegalAcceptance,
    LobbyRemoval,
    NewsReaction,
    Notification,
    NotificationPreference,
    PushSubscription,
    RateLimitHit,
    Report,
    SecurityEvent,
    TradeOfferRow,
    User,
    UserSession,
)
from ..settings import Settings, get_settings
from . import feedback

PRACTICE_DAYS = 7


def _rowcount(result) -> int:
    return max(result.rowcount or 0, 0)


def abandoned_lobbies(db: Session, days: int) -> list[int]:
    """Rooms that never started and had no activity (created, someone joined, a wall message)
    for `days` days."""
    cutoff = utcnow() - timedelta(days=days)
    recent_join = exists().where(GameParticipant.game_id == Game.id, GameParticipant.joined_at >= cutoff)
    recent_message = exists().where(GameMessage.game_id == Game.id, GameMessage.created_at >= cutoff)
    return list(db.scalars(
        select(Game.id).where(Game.status == "lobby", Game.created_at < cutoff, ~recent_join, ~recent_message)
    ))


def practice_of(db: Session, user_id: int) -> list[int]:
    """This person's practice games (services.practice): one, as a rule."""
    return list(db.scalars(
        select(Game.id).join(GameParticipant, GameParticipant.game_id == Game.id)
        .where(Game.practice.is_(True), GameParticipant.user_id == user_id)
    ))


def stale_practice(db: Session) -> list[int]:
    """Practice games, finished or not, where nothing has happened for a week."""
    cutoff = utcnow() - timedelta(days=PRACTICE_DAYS)
    played = exists().where(GameEvent.game_id == Game.id, GameEvent.created_at >= cutoff)
    return list(db.scalars(select(Game.id).where(Game.practice.is_(True), Game.created_at < cutoff, ~played)))


def expire_chat_images(db: Session, days: int) -> int:
    """Chat pictures (#253) of games that ended (finished, or archived by the administration)
    more than `days` days ago: their bytes go, the row stays so the wall says «picture expired»."""
    cutoff = utcnow() - timedelta(days=days)
    over = select(Game.id).where(or_(Game.finished_at < cutoff, Game.archived_at < cutoff))
    return _rowcount(db.execute(
        update(GameMessageImage)
        .where(GameMessageImage.expired_at.is_(None), GameMessageImage.game_id.in_(over))
        .values(data=None, size=0, expired_at=utcnow())
        .execution_options(synchronize_session=False)
    ))


def delete_games(db: Session, game_ids: list[int]) -> None:
    """Delete games and everything hanging from them (explicitly: SQLite does not cascade)."""
    if not game_ids:
        return
    seats = select(GameParticipant.id).where(GameParticipant.game_id.in_(game_ids))
    auctions = select(AuctionRow.id).where(AuctionRow.game_id.in_(game_ids))
    db.execute(delete(AuctionBid).where(AuctionBid.auction_id.in_(auctions)))
    db.execute(delete(AuctionRow).where(AuctionRow.game_id.in_(game_ids)))
    db.execute(update(TradeOfferRow).where(TradeOfferRow.game_id.in_(game_ids)).values(counter_of_id=None))
    db.execute(delete(TradeOfferRow).where(TradeOfferRow.game_id.in_(game_ids)))
    db.execute(update(Report).where(Report.game_id.in_(game_ids)).values(game_id=None))
    db.execute(delete(GameMessageImage).where(GameMessageImage.game_id.in_(game_ids)))
    db.execute(delete(GameMessage).where(GameMessage.participant_id.in_(seats)))
    db.execute(delete(NewsReaction).where(NewsReaction.event_id.in_(
        select(GameEvent.id).where(GameEvent.game_id.in_(game_ids)))))
    db.execute(delete(GameFeats).where(GameFeats.game_id.in_(game_ids)))
    db.execute(delete(GameEvent).where(GameEvent.game_id.in_(game_ids)))
    db.execute(delete(Notification).where(Notification.game_id.in_(game_ids)))
    db.execute(update(Invitation).where(Invitation.game_id.in_(game_ids)).values(game_id=None))
    db.execute(delete(LobbyRemoval).where(LobbyRemoval.game_id.in_(game_ids)))
    db.execute(delete(GameParticipant).where(GameParticipant.game_id.in_(game_ids)))
    db.execute(delete(Game).where(Game.id.in_(game_ids)))


def stale_unverified_accounts(db: Session, settings: Settings) -> list[int]:
    """Accounts that never verified their e-mail within the period and never sat at a table.

    Only when e-mail is configured: without it nobody *can* verify, so nothing is stale. An
    account with a seat in any game (even a finished one) or an admin account is never touched.
    """
    if not settings.email_enabled:
        return []
    cutoff = utcnow() - timedelta(days=settings.retention_unverified_days)
    has_seat = exists().where(GameParticipant.user_id == User.id)
    return list(db.scalars(
        select(User.id).where(
            User.email_verified_at.is_(None), User.created_at < cutoff, User.is_admin.is_(False), ~has_seat
        )
    ))


def delete_users(db: Session, user_ids: list[int]) -> None:
    """Delete accounts that have no seats (see stale_unverified_accounts) and their personal data."""
    if not user_ids:
        return
    db.execute(delete(NewsReaction).where(NewsReaction.achievement_id.in_(
        select(Achievement.id).where(Achievement.user_id.in_(user_ids)))))
    for model in (UserSession, PushSubscription, NotificationPreference, EmailToken, Notification,
                  LegalAcceptance, SecurityEvent, LobbyRemoval, NewsReaction, Achievement):
        db.execute(delete(model).where(model.user_id.in_(user_ids)))
    feedback.drop(db, Feedback.user_id.in_(user_ids))
    db.execute(update(InvitationUse).where(InvitationUse.user_id.in_(user_ids)).values(user_id=None))
    db.execute(update(Invitation).where(Invitation.created_by.in_(user_ids)).values(created_by=None))
    db.execute(update(Game).where(Game.created_by.in_(user_ids)).values(created_by=None))
    db.execute(update(Report).where(Report.reporter_id.in_(user_ids)).values(reporter_id=None))
    db.execute(update(Report).where(Report.target_user_id.in_(user_ids)).values(target_user_id=None, excerpt=None))
    db.execute(delete(User).where(User.id.in_(user_ids)))


def purge(db: Session, settings: Settings | None = None) -> dict[str, int]:
    """Apply every retention rule. Returns how many rows each one removed. Does not commit."""
    s = settings or get_settings()
    now = utcnow()
    done: dict[str, int] = {}
    done["sessions"] = _rowcount(db.execute(delete(UserSession).where(UserSession.expires_at < now)))
    done["email_tokens"] = _rowcount(
        db.execute(delete(EmailToken).where(EmailToken.expires_at < now - timedelta(days=1)))
    )
    done["security_events"] = _rowcount(db.execute(delete(SecurityEvent).where(
        SecurityEvent.created_at < now - timedelta(days=s.retention_security_days)
    )))
    done["notifications"] = _rowcount(db.execute(delete(Notification).where(
        Notification.status != "pending",
        Notification.created_at < now - timedelta(days=s.retention_notification_days),
    )))
    done["rate_limits"] = _rowcount(
        db.execute(delete(RateLimitHit).where(RateLimitHit.created_at < now - timedelta(days=1)))
    )
    # waiting list (#27): never confirmed, or already answered
    done["access_unconfirmed"] = _rowcount(db.execute(delete(AccessRequest).where(
        AccessRequest.status == "unconfirmed",
        AccessRequest.created_at < now - timedelta(days=s.retention_access_unconfirmed_days),
    )))
    done["access_decided"] = _rowcount(db.execute(delete(AccessRequest).where(
        AccessRequest.status.in_(("approved", "declined")),
        AccessRequest.decided_at < now - timedelta(days=s.retention_access_decided_days),
    )))
    # reports (#130) already resolved or dismissed
    done["reports_closed"] = _rowcount(db.execute(delete(Report).where(
        Report.status != "open", Report.resolved_at < now - timedelta(days=s.retention_report_days),
    )))
    # the mailbox: already answered or archived
    done["feedback_closed"] = feedback.drop(
        db, Feedback.status != "open", Feedback.closed_at < now - timedelta(days=s.retention_feedback_days))
    done["chat_images"] = expire_chat_images(db, s.retention_chat_image_days)
    lobbies = abandoned_lobbies(db, s.retention_lobby_days)
    delete_games(db, lobbies)
    done["lobbies"] = len(lobbies)
    practice = stale_practice(db)
    delete_games(db, practice)
    done["practice"] = len(practice)
    users = stale_unverified_accounts(db, s)
    delete_users(db, users)
    done["unverified_accounts"] = len(users)
    return done


__all__ = ["abandoned_lobbies", "delete_games", "delete_users", "expire_chat_images", "practice_of",
           "purge", "stale_practice", "stale_unverified_accounts"]

