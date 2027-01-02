"""SQLAlchemy models. See docs/DESIGN.md for the reasoning behind the schema."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    false,
    select,
)
from sqlalchemy.dialects.mysql import MEDIUMBLOB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base, BigId, utcnow

PIECES = (
    "octopus", "empanada", "bagpipe", "scallop", "umbrella", "granary", "cow", "witch", "lighthouse", "barnacle",
    "queimada", "sardine", "censer",  # v2.4.0 (#111); same order as PIECE_GLYPHS in frontend Piece.svelte
    "crab",  # v2.11.0 (#151): the nécora. "barnacle" is drawn as a mussel and "granary" named canizo now
)
LOCALES = ("es", "gl")


# the revision of the achievements (services/feats.py): a new account starts up to date
FEATS_REV = 1


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    # until when they can go on without confirming the address (v3); None: no hurry (services.signup)
    verify_by: Mapped[datetime | None] = mapped_column(DateTime)
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(40))
    piece: Mapped[str] = mapped_column(String(20), default="octopus")
    avatar_color: Mapped[str] = mapped_column(String(9), default="#366c29")
    locale: Mapped[str] = mapped_column(String(5), default="es")
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime)
    # interface preferences: {"theme": "ria", "view": "2d", "sound": false, "motion": "full"}
    ui_prefs: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    # vacation mode: while in the future, your turns are auto-played quickly and "your turn" is muted
    away_until: Mapped[datetime | None] = mapped_column(DateTime)
    # quiet hours for game notifications, minutes after local midnight (None = off)
    quiet_start: Mapped[int | None] = mapped_column(Integer)
    quiet_end: Mapped[int | None] = mapped_column(Integer)
    timezone: Mapped[str] = mapped_column(String(64), default="Europe/Madrid", server_default="Europe/Madrid")
    # set by an admin in an extreme case (#33): the account cannot sign in until enabled again
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime)
    # how texts about you are worded (#74): "f" feminine, "m" masculine, "n" neutral (rephrased)
    address: Mapped[str] = mapped_column(String(1), default="n", server_default="n")
    pronouns: Mapped[str | None] = mapped_column(String(20))  # free text shown next to your name
    username: Mapped[str | None] = mapped_column(String(20), unique=True)  # @nick, lowercase
    # until v3, the day they last saw "O Xornal"; not used any more (kept so that a rollback still works)
    last_paper_date: Mapped[date | None] = mapped_column(Date)
    # two-step verification (#129): the TOTP secret, encrypted with PTASPOLY_TOTP_KEY; on once confirmed
    totp_secret: Mapped[str | None] = mapped_column(String(255))
    totp_enabled_at: Mapped[datetime | None] = mapped_column(DateTime)
    # the newest app version whose "what's new" this player has seen ("v1.3.0"); None = never
    last_seen_version: Mapped[str | None] = mapped_column(String(20))
    # the newest version announced to them with a notice (#339); here and not in the outbox, which is purged
    notified_version: Mapped[str | None] = mapped_column(String(20))
    # when they were last reminded that the game is still here (services/comeback.py)
    nudged_at: Mapped[datetime | None] = mapped_column(DateTime)
    # friends (#26): a code to share so someone can send you a request without knowing your @nick;
    # made the first time it is needed and changed whenever you want (the old one stops working)
    friend_code: Mapped[str | None] = mapped_column(String(12), unique=True)
    # the profile your friends see: a phrase, the drawing on top and the parts you hide (services/profiles.py)
    motto: Mapped[str | None] = mapped_column(String(80))
    cover: Mapped[str] = mapped_column(String(20), default="vila", server_default="vila")
    profile_hidden: Mapped[list[str] | None] = mapped_column(JSON)
    # achievements (services/achievements.py): the prizes being worn, the medals chosen for the profile
    # and the revision of the list with which this person's were last worked out (0 = never)
    frame: Mapped[str | None] = mapped_column(String(20))
    title: Mapped[str | None] = mapped_column(String(20))
    showcase: Mapped[list[str] | None] = mapped_column(JSON)
    feats_rev: Mapped[int] = mapped_column(Integer, default=FEATS_REV, server_default="0")
    # since when they have the game in Galician (None: they do not), for the achievement of playing in it
    gl_since: Mapped[datetime | None] = mapped_column(DateTime)
    # «De la casa»: somebody special, marked by the administration; they can keep it to themselves
    house: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    house_hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class UserSession(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    last_used_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    user_agent: Mapped[str | None] = mapped_column(String(255))
    ip_prefix: Mapped[str | None] = mapped_column(String(64))

    user: Mapped[User] = relationship()


class Invitation(Base):
    __tablename__ = "invitations"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    game_id: Mapped[int | None] = mapped_column(ForeignKey("games.id", ondelete="SET NULL"))
    max_uses: Mapped[int] = mapped_column(Integer, default=1)
    uses: Mapped[int] = mapped_column(Integer, default=0)
    grants_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class AccessRequest(Base):
    """Waiting list (#27): someone without an invitation asks to come in; an admin lets them in.

    unconfirmed (e-mail link not opened yet) → pending → approved | declined. An approved request
    gets a one-use invitation, sent by e-mail. E-mails go out from the worker: ``mail`` says which
    one is due and ``mail_link`` holds its link until it is sent (then both are cleared).
    """

    __tablename__ = "access_requests"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    display_name: Mapped[str] = mapped_column(String(40))
    locale: Mapped[str] = mapped_column(String(5), default="es")
    status: Mapped[str] = mapped_column(String(12), default="unconfirmed", index=True)
    token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    invitation_id: Mapped[int | None] = mapped_column(ForeignKey("invitations.id", ondelete="SET NULL"))
    mail: Mapped[str | None] = mapped_column(String(12))  # confirm | approved
    mail_link: Mapped[str | None] = mapped_column(String(400))
    mail_attempts: Mapped[int] = mapped_column(Integer, default=0)
    mail_next_at: Mapped[datetime | None] = mapped_column(DateTime)


class InvitationUse(Base):
    __tablename__ = "invitation_uses"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    invitation_id: Mapped[int] = mapped_column(ForeignKey("invitations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    used_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class RecoveryCode(Base):
    """One-time codes to sign in when the authenticator app is lost (#129). Only their sha256."""

    __tablename__ = "recovery_codes"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    used_at: Mapped[datetime | None] = mapped_column(DateTime)


class EmailToken(Base):
    """One-time tokens sent by e-mail: verify address, reset password, change address."""

    __tablename__ = "email_tokens"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(20))  # verify | reset | change_email
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    new_email: Mapped[str | None] = mapped_column(String(254))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)


class LegalAcceptance(Base):
    __tablename__ = "legal_acceptances"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    document: Mapped[str] = mapped_column(String(20))  # terms | privacy
    version: Mapped[int] = mapped_column(Integer)
    accepted_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class NotificationPreference(Base):
    __tablename__ = "notification_preferences"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    channel: Mapped[str] = mapped_column(String(10), primary_key=True)  # push | email
    kind: Mapped[str] = mapped_column(String(30), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    endpoint: Mapped[str] = mapped_column(Text)
    endpoint_hash: Mapped[str] = mapped_column(String(64), unique=True)
    p256dh: Mapped[str] = mapped_column(String(255))
    auth: Mapped[str] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime)
    failures: Mapped[int] = mapped_column(Integer, default=0)


class Game(Base):
    __tablename__ = "games"
    __table_args__ = (Index("ix_games_status_deadline", "status", "turn_deadline"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    public_id: Mapped[str] = mapped_column(String(16), unique=True)
    name: Mapped[str] = mapped_column(String(60))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(12), default="lobby")  # lobby|active|finished|abandoned
    board_id: Mapped[str] = mapped_column(String(40))
    board_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON)
    settings: Mapped[dict[str, Any]] = mapped_column(JSON)
    state: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    version: Mapped[int] = mapped_column(Integer, default=0)  # engine state version (optimistic locking)
    # bumped on any visible change (state, trade offers, bids): what clients poll for
    activity: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    turn_number: Mapped[int] = mapped_column(Integer, default=0)
    current_participant_id: Mapped[int | None] = mapped_column(BigId)
    turn_started_at: Mapped[datetime | None] = mapped_column(DateTime)
    turn_deadline: Mapped[datetime | None] = mapped_column(DateTime)
    reminder_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    # «Perdón divino»: when God answers the prayer under way (a copy of state.prayer.until, for the worker)
    prayer_until: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    winner_participant_id: Mapped[int | None] = mapped_column(BigId)
    # archived by the administration (#116): out of everyone's lists; it can be unarchived
    archived_at: Mapped[datetime | None] = mapped_column(DateTime)
    # on hold by the administration, since when: nothing moves until a player comes back (services.pause)
    paused_at: Mapped[datetime | None] = mapped_column(DateTime)
    # public room (#34): listed in «Find a game» while it waits for people
    public: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    # a practice game (services.practice): one person and two bots, no clock, no notices, counted nowhere
    practice: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")

    participants: Mapped[list[GameParticipant]] = relationship(
        back_populates="game", order_by="GameParticipant.id", cascade="all, delete-orphan"
    )
    auctions: Mapped[list[AuctionRow]] = relationship(order_by="AuctionRow.id", viewonly=True)
    trade_offers: Mapped[list[TradeOfferRow]] = relationship(order_by="TradeOfferRow.id", viewonly=True)


# The games that count: every number, achievement, piece of news and list of the past asks for this.
COUNTS = Game.practice.is_(False)
# The running games the clock counts for, and the auctions and trade offers of those.
RUNNING = (Game.status == "active") & Game.paused_at.is_(None)


def of_running(game_id):
    return game_id.not_in(select(Game.id).where(Game.paused_at.is_not(None)))


class LobbyRemoval(Base):
    """Someone the creator removed from a room before it started (#34): they cannot come back."""

    __tablename__ = "lobby_removals"
    __table_args__ = (UniqueConstraint("game_id", "user_id"),)  # also serves to look up by game

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class GameParticipant(Base):
    __tablename__ = "game_participants"
    # the first one also serves to look up by game: no index of its own for game_id
    __table_args__ = (UniqueConstraint("game_id", "user_id"), UniqueConstraint("game_id", "seat"))

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    # NULL once the account is deleted: the seat stays, anonymised
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    seat: Mapped[int | None] = mapped_column(Integer)
    piece: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(12), default="active")  # active|dormant|bankrupt|left
    consecutive_timeouts: Mapped[int] = mapped_column(Integer, default=0)
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_seen_seq: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # for "while you were away"
    # set while the player has the game open (live stream): no push about it meanwhile
    watching_until: Mapped[datetime | None] = mapped_column(DateTime)
    # "play for me": the worker plays this player's turns without removing them from the game
    autopilot: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    autopilot_since: Mapped[datetime | None] = mapped_column(DateTime)  # None while it is off
    last_read_message_id: Mapped[int] = mapped_column(BigId, default=0, server_default="0")  # game wall
    # a bot (#250): a seat the server plays, with no account (user_id stays NULL) and a name of its own
    is_bot: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    bot_name: Mapped[str | None] = mapped_column(String(40))

    game: Mapped[Game] = relationship(back_populates="participants")
    user: Mapped[User | None] = relationship()

    @property
    def engine_id(self) -> str:
        return f"p{self.id}"


class GameMessage(Base):
    """The game wall: short messages between players. Only shown in the app (no push, save @mentions)."""

    __tablename__ = "game_messages"
    __table_args__ = (Index("ix_game_messages_game_id_id", "game_id", "id"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    participant_id: Mapped[int] = mapped_column(ForeignKey("game_participants.id", ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime)  # the text is erased on delete
    # hidden by the administration (#130): nobody sees it any more; the text stays for the record
    hidden_at: Mapped[datetime | None] = mapped_column(DateTime)
    hidden_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


# MEDIUMBLOB on MariaDB (up to 16 MB; a plain BLOB stops at 64 KB), BLOB on SQLite
ImageBytes = LargeBinary().with_variant(MEDIUMBLOB(), "mysql", "mariadb")


class GameMessageImage(Base):
    """The picture of a wall message (#253), at most one per message, stored in the database.

    In a table of its own so that reading the wall never loads the bytes. Erased with its message
    (by its author, the administration, account deletion). Retention empties ``data`` some days after
    the game ends and sets ``expired_at``, so the wall can say «picture expired». See services/images.py.
    """

    __tablename__ = "game_message_images"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("game_messages.id", ondelete="CASCADE"), unique=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    content_type: Mapped[str] = mapped_column(String(20))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    size: Mapped[int] = mapped_column(Integer)
    data: Mapped[bytes | None] = mapped_column(ImageBytes)  # None once expired
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expired_at: Mapped[datetime | None] = mapped_column(DateTime)


class GameEvent(Base):
    __tablename__ = "game_events"
    # game, kind and date: the home screen looks for a few kinds of event across all your games
    __table_args__ = (UniqueConstraint("game_id", "seq"), Index("ix_game_events_game_kind", "game_id", "kind", "created_at"))

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(Integer)
    turn_number: Mapped[int] = mapped_column(Integer)
    participant_id: Mapped[int | None] = mapped_column(BigId)
    kind: Mapped[str] = mapped_column(String(40))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    auto: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class GameFeats(Base):
    """What each player of a game has done so far, worked out from its events for the achievements (v3).

    Only the worker writes it. It can be thrown away: it is worked out again from the first event."""

    __tablename__ = "game_feats"

    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), primary_key=True, autoincrement=False)
    rev: Mapped[int] = mapped_column(Integer)  # of the code that worked it out (services/feats.py)
    version: Mapped[int] = mapped_column(Integer)  # of the game: another one means that there is more to read
    seq: Mapped[int] = mapped_column(Integer)  # the last event read
    data: Mapped[dict[str, Any]] = mapped_column(JSON)


class Achievement(Base):
    """A level of an achievement that somebody has reached (v3). Never taken away."""

    __tablename__ = "achievements"
    __table_args__ = (UniqueConstraint("user_id", "key", "level"),)  # also serves to look up by person

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    key: Mapped[str] = mapped_column(String(30))
    level: Mapped[int] = mapped_column(Integer, default=1)
    reached_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)  # when it was written down
    happened_at: Mapped[datetime | None] = mapped_column(DateTime)  # when they did it, if it was one moment
    detail: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    quiet: Mapped[bool] = mapped_column(Boolean, default=False)  # from before: it does not make the news
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime)


class NewsReaction(Base):
    """A reaction to a piece of news of "O Xornal" (v3): one for each person and event or achievement."""

    __tablename__ = "news_reactions"
    # they also serve to look up by event and by achievement
    __table_args__ = (UniqueConstraint("event_id", "user_id"), UniqueConstraint("achievement_id", "user_id"))

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    event_id: Mapped[int | None] = mapped_column(ForeignKey("game_events.id", ondelete="CASCADE"))
    achievement_id: Mapped[int | None] = mapped_column(ForeignKey("achievements.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # viva|jaja|pesame
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Notification(Base):
    """Transactional outbox: written together with the change that caused it."""

    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_status_next", "status", "next_attempt_at"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    game_id: Mapped[int | None] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(30))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    dedup_key: Mapped[str] = mapped_column(String(191), unique=True)
    status: Mapped[str] = mapped_column(String(10), default="pending")  # pending|sent|failed|skipped
    channel_used: Mapped[str | None] = mapped_column(String(10))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_error: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)


class SecurityEvent(Base):
    __tablename__ = "security_events"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    ip_prefix: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    # what an administration action was about, e.g. "game:Ab12Cd34"
    detail: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class SoundtrackTrack(Base):
    """A track the administration uploaded for a moment of a board (v3.1). A moment without any plays the game's own music.

    The sound is in ``soundtrack_chunks``. Neither table's rows go in the backups (deploy/scripts/backup.sh)."""

    __tablename__ = "soundtrack_tracks"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    board_id: Mapped[str] = mapped_column(String(40), index=True)
    moment: Mapped[str] = mapped_column(String(20), default="game")  # services/soundtrack.py: MOMENTS
    title: Mapped[str] = mapped_column(String(80))
    content_type: Mapped[str] = mapped_column(String(20))
    size: Mapped[int] = mapped_column(Integer)
    seconds: Mapped[int] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True)  # off: kept, but it does not play
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SoundtrackChunk(Base):
    """A piece of a track's file, all of the same size but the last one: a whole one is never in memory."""

    __tablename__ = "soundtrack_chunks"

    track_id: Mapped[int] = mapped_column(ForeignKey("soundtrack_tracks.id", ondelete="CASCADE"), primary_key=True)
    seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    data: Mapped[bytes] = mapped_column(ImageBytes)


class ServerSetting(Base):
    """What the administration switches from the app, for the whole server (v3): a name and its value."""

    __tablename__ = "server_settings"

    name: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class RateLimitHit(Base):
    __tablename__ = "rate_limit_hits"
    __table_args__ = (Index("ix_rate_limit_bucket_time", "bucket", "created_at"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    bucket: Mapped[str] = mapped_column(String(191))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class TradeOfferRow(Base):
    """A pending trade between two players. Only executed (by the engine) when accepted."""

    __tablename__ = "trade_offers"
    __table_args__ = (Index("ix_trade_offers_status_expires", "status", "expires_at"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    public_id: Mapped[str] = mapped_column(String(16), unique=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"), index=True)
    from_participant_id: Mapped[int] = mapped_column(ForeignKey("game_participants.id", ondelete="CASCADE"))
    to_participant_id: Mapped[int] = mapped_column(ForeignKey("game_participants.id", ondelete="CASCADE"))
    # {give_cash, give_squares, give_jail_cards, receive_cash, receive_squares, receive_jail_cards}
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    note: Mapped[str | None] = mapped_column(String(140))
    # pending | accepted | rejected | cancelled | expired | invalid | countered
    status: Mapped[str] = mapped_column(String(12), default="pending")
    status_reason: Mapped[str | None] = mapped_column(String(60))
    counter_of_id: Mapped[int | None] = mapped_column(ForeignKey("trade_offers.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)


class AuctionRow(Base):
    """Wall-clock side of an engine auction (the engine only knows the square and the minimum bid)."""

    __tablename__ = "auctions"
    __table_args__ = (UniqueConstraint("game_id", "auction_key"), Index("ix_auctions_status_ends", "status", "ends_at"))

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id", ondelete="CASCADE"))
    auction_key: Mapped[str] = mapped_column(String(16))
    square: Mapped[str] = mapped_column(String(40))
    opened_by_participant_id: Mapped[int | None] = mapped_column(BigId)
    status: Mapped[str] = mapped_column(String(12), default="open")  # open | resolved | cancelled
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    ends_at: Mapped[datetime] = mapped_column(DateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)
    winner_participant_id: Mapped[int | None] = mapped_column(BigId)
    price: Mapped[int | None] = mapped_column(Integer)

    bids: Mapped[list[AuctionBid]] = relationship(cascade="all, delete-orphan", order_by="AuctionBid.updated_at")


class AuctionBid(Base):
    __tablename__ = "auction_bids"
    __table_args__ = (UniqueConstraint("auction_id", "participant_id"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    auction_id: Mapped[int] = mapped_column(ForeignKey("auctions.id", ondelete="CASCADE"))
    participant_id: Mapped[int] = mapped_column(ForeignKey("game_participants.id", ondelete="CASCADE"))
    amount: Mapped[int | None] = mapped_column(Integer)  # NULL = pass
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Friendship(Base):
    """Two people who are friends (#26), or a request between them while ``accepted_at`` is empty.

    One row per pair, stored with the lower user id first so a pair can never appear twice.
    """

    __tablename__ = "friendships"
    __table_args__ = (UniqueConstraint("user_a", "user_b"),)  # also serves to look up by user_a

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_a: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    user_b: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime)

    def other(self, user_id: int) -> int:
        return self.user_b if user_id == self.user_a else self.user_a


class UserBlock(Base):
    """Someone you blocked (#26): no requests or game invitations from them, and you stop being friends."""

    __tablename__ = "user_blocks"
    __table_args__ = (UniqueConstraint("blocker_id", "blocked_id"),)  # also serves to look up by blocker

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    blocker_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    blocked_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


REPORT_KINDS = ("wall_message", "user")
REPORT_REASONS = ("spam", "insultos", "acoso", "contenido_sexual", "otro")
REPORT_STATUSES = ("open", "resolved", "dismissed")


class Report(Base):
    """A report (#130): someone tells the administration about a wall message or a person.

    The reported person is never told. ``target_id`` is a ``game_messages.id`` or a ``users.id``
    depending on ``target_kind``; ``target_user_id`` is always the person reported (the author of
    the message) and ``excerpt`` keeps the message as it was when reported, in case it is deleted.
    """

    __tablename__ = "reports"
    __table_args__ = (Index("ix_reports_status_created", "status", "created_at"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    reporter_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    target_kind: Mapped[str] = mapped_column(String(20))  # wall_message | user
    target_id: Mapped[int] = mapped_column(BigId)
    target_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    game_id: Mapped[int | None] = mapped_column(ForeignKey("games.id", ondelete="SET NULL"))
    reason: Mapped[str] = mapped_column(String(20))  # see REPORT_REASONS
    details: Mapped[str | None] = mapped_column(String(300))
    excerpt: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    status: Mapped[str] = mapped_column(String(10), default="open")  # open | resolved | dismissed
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)
    action: Mapped[str | None] = mapped_column(String(20))  # what was done: see services/reports.ACTIONS


FEEDBACK_STATUSES = ("open", "answered", "archived")


class Feedback(Base):
    """The mailbox (v3): what someone tells the administration, which can answer it once.

    It goes with the account of whoever wrote it. ``closed_*`` is the answer or the archiving, and
    ``read_at`` when they read the answer.
    """

    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(BigId, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # idea | complaint | bug | praise
    text: Mapped[str] = mapped_column(String(1000))
    app_version: Mapped[str | None] = mapped_column(String(40))  # the server's when it was sent
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    status: Mapped[str] = mapped_column(String(10), default="open", index=True)  # see FEEDBACK_STATUSES
    reply: Mapped[str | None] = mapped_column(String(1000))
    closed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    read_at: Mapped[datetime | None] = mapped_column(DateTime)
