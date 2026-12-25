"""Friends (#26): find someone by @nick or friend code, requests, blocks and inviting friends to a room."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from ..db import get_db, utcnow
from ..models import Friendship, User
from ..security import check_rate_limit, get_current_user
from ..services import friends as svc
from ..services import games as games_svc
from ..services.profiles import profile
from ..services.stats import all_numbers

router = APIRouter(prefix="/friends", tags=["friends"])

LOOKUPS_PER_MINUTE = 30  # looking people up one by one; enough to type, too few to sweep @nicks
REQUESTS_PER_DAY = 40


class WhoIn(BaseModel):
    nick: str | None = Field(default=None, max_length=40)
    code: str | None = Field(default=None, max_length=16)

    @model_validator(mode="after")
    def one_of(self):
        if not (self.nick or self.code):
            raise ValueError("nick or code")
        return self


class InviteIn(BaseModel):
    user_ids: list[int] = Field(min_length=1, max_length=5)


@router.get("")
def overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = svc.overview(db, user)
    db.commit()  # the friend code is made the first time
    return data


@router.get("/lookup")
def lookup(
    nick: str | None = Query(default=None, max_length=40),
    code: str | None = Query(default=None, max_length=16),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """One person, so you can check it is the right one before sending the request."""
    check_rate_limit(db, f"friends:lookup:{user.id}", LOOKUPS_PER_MINUTE, 60)
    db.commit()
    if not (nick or code):
        raise games_svc.error("nick_or_code_needed")
    target = svc.find_person(db, user, nick, code)
    return {**svc.person(target), "relation": svc.relation(db, user, target)}


def _friend(db: Session, user: User, user_id: int) -> tuple[User, Friendship]:
    friend, f = db.get(User, user_id), svc.friendship_between(db, user.id, user_id)
    if friend is None or friend.disabled_at is not None or f is None or not f.accepted_at:
        raise games_svc.error("person_not_found", status.HTTP_404_NOT_FOUND)
    return friend, f


@router.get("/{user_id}/profile")
def friend_profile(user_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """A friend's page. For anyone else, the same answer as if there were nobody."""
    friend, f = _friend(db, user, user_id)
    return profile(db, friend, user, utcnow(), f)


@router.get("/{user_id}/numbers")
def friend_numbers(user_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """All the numbers of a friend, by subject (v3). Hidden ones are just not there."""
    friend, _ = _friend(db, user, user_id)
    if "numbers" in (friend.profile_hidden or []):
        raise games_svc.error("person_not_found", status.HTTP_404_NOT_FOUND)
    return {"name": friend.display_name, "mine": False, "numbers": all_numbers(db, friend, utcnow())}


@router.post("/requests", status_code=status.HTTP_201_CREATED)
def send_request(body: WhoIn | None = None, user_id: int | None = Query(default=None),
                 user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """By @nick or code, or by id for someone you played with (the suggestions, who may have no @nick)."""
    check_rate_limit(db, f"friends:request:{user.id}", REQUESTS_PER_DAY, 86400)
    db.commit()
    if user_id is not None:
        target = db.get(User, user_id)
        if (target is None or target.disabled_at is not None or not svc.played_together(db, user.id, user_id)
                or svc.has_blocked(db, user_id, user.id)):
            raise games_svc.error("person_not_found", status.HTTP_404_NOT_FOUND)
    elif body is not None:
        target = svc.find_person(db, user, body.nick, body.code)
    else:
        raise games_svc.error("nick_or_code_needed")
    f = svc.send_request(db, user, target)
    db.commit()
    return {"friendship_id": f.id, "relation": svc.relation(db, user, target)}


@router.post("/requests/{friendship_id}/accept")
def accept(friendship_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    f = svc.accept_by_id(db, user, friendship_id)
    db.commit()
    return {"friendship_id": f.id, "relation": "friend"}


@router.delete("/{friendship_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove(friendship_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Reject a request, cancel one you sent, or stop being friends."""
    svc.remove(db, user, friendship_id)
    db.commit()


@router.post("/code")
def new_code(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """A new friend code: the old one stops working (if it was shared where it should not be)."""
    check_rate_limit(db, f"friends:code:{user.id}", 10, 86400)
    code = svc.rotate_friend_code(db, user)
    db.commit()
    return {"code": code}


@router.post("/blocks", status_code=status.HTTP_201_CREATED)
def block(body: WhoIn | None = None, user_id: int | None = Query(default=None),
          user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Block by @nick / code, or by id for someone already on your lists (a request, a friend)."""
    if user_id is not None:
        target = db.get(User, user_id)
        if target is None or not _knows(db, user, user_id):
            raise games_svc.error("person_not_found", status.HTTP_404_NOT_FOUND)
    elif body is not None:
        target = svc.find_person(db, user, body.nick, body.code)
    else:
        raise games_svc.error("nick_or_code_needed")
    b = svc.block(db, user, target)
    db.commit()
    return {"block_id": b.id}


def _knows(db: Session, me: User, other_id: int) -> bool:
    """Someone you can block by id: on your lists (a friendship or request) or met in a game."""
    if svc.friendship_between(db, me.id, other_id) is not None:
        return True
    return svc.played_together(db, me.id, other_id)


@router.delete("/blocks/{block_id}", status_code=status.HTTP_204_NO_CONTENT)
def unblock(block_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    svc.unblock(db, user, block_id)
    db.commit()


@router.post("/invite/{public_id}")
def invite(public_id: str, body: InviteIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Seat friends in a room that is waiting; each gets a notice and can leave."""
    check_rate_limit(db, f"friends:invite:{user.id}", 60, 86400)
    game = games_svc.get_game(db, public_id, lock=True)
    added = svc.invite_to_game(db, game, user, body.user_ids)
    db.commit()
    return {"added": added}
