"""Achievements (v3): what there is to get, how far each person is, and claiming the prizes.

The worker reads the events of each game once (`read_games`, with services/feats.py) and leaves the
facts of every seat in `game_feats`. Adding up those of all your games gives how far you are; what you
reach is written down in `achievements`, one row for each level, and never taken away. Prizes are only
for show and have to be claimed.

The first time somebody's achievements are worked out (the games played before v3, or when a release
brings new ones), what comes up is `quiet`: it waits to be claimed but does not make the news.
"""

from __future__ import annotations

import copy
import logging
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import status
from sqlalchemy import and_, delete, exists, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, defer

from ptaspoly_engine import list_boards

from ..db import utcnow
from ..models import COUNTS, Achievement, Game, GameEvent, GameFeats, GameParticipant, NewsReaction, User
from ..settings import get_settings
from .feats import REV, Ev, fold, new_facts
from .games import error

log = logging.getLogger("ptaspoly.achievements")
STARTED = ("active", "finished")
SHOWCASE = 3
ALMOST = 2  # how many are told in «Te falta poco»


# ---------------------------------------------------------------- adding up


@dataclass
class Played:
    """One game of somebody's, with the facts of their seat."""

    game_id: int
    board: dict[str, Any]
    seat: dict[str, Any]
    me: str
    facts: dict[str, Any]
    finished: bool
    won: bool
    started_at: datetime | None
    finished_at: datetime | None
    people: dict[str, int | None]  # who sat there: engine id → account
    bots: int

    @property
    def stayed(self) -> bool:
        """It ended, and they had not given up: going bankrupt is also playing it to the end."""
        return self.finished and not self.seat.get("resigned")

    @property
    def fought(self) -> bool:
        """Somebody else held on: not everyone else just left."""
        return any(not s.get("resigned") for k, s in self.facts["seats"].items() if k != self.me)

    @property
    def second(self) -> bool:
        worth = self.facts.get("worth") or {}
        if self.won or not self.stayed or len(self.people) < 3:
            return False
        if self.me in worth:
            return sum(1 for v in worth.values() if v > worth[self.me]) <= 1
        # everyone else went bankrupt: second is who held out longest
        return len(worth) <= 1 and self.facts["outs"][-1:] == [self.me]


@dataclass
class Totals:
    """Everything somebody has done, over all their games."""

    games: list[Played]
    zone: ZoneInfo
    boards: list[str]
    reacted: int = 0  # reactions given to the news
    applause: int = 0  # the most reactions a piece of news of theirs got
    got: set[str] = field(default_factory=set)  # achievements they already have
    gl_since: datetime | None = None  # since when they have the game in Galician, without a break
    n: Counter[str] = field(default_factory=Counter)
    top: dict[str, int] = field(default_factory=dict)
    all: dict[str, set[str]] = field(default_factory=dict)
    first: dict[str, tuple[str, dict[str, Any]]] = field(default_factory=dict)  # fact → when, and the seat

    def __post_init__(self) -> None:
        for g in self.games:
            self.n.update(g.seat["n"])
            for k, v in g.seat["top"].items():
                self.top[k] = max(v, self.top.get(k, 0))
            for k, v in g.seat["all"].items():
                self.all.setdefault(k, set()).update(v)
            for k, v in g.seat["at"].items():
                if k not in self.first or str(v) < self.first[k][0]:
                    self.first[k] = (str(v), g.seat)
        self.over = sorted((g for g in self.games if g.finished),
                           key=lambda g: (g.finished_at or datetime.min, g.game_id))
        self.wins = [g for g in self.over if g.won]

    def day(self, at: datetime) -> Any:
        return at.replace(tzinfo=UTC).astimezone(self.zone).date()


Value = tuple[int, int]  # the most they got to, and how far they are now (a streak can break)


def _best(value: int) -> Value:
    return value, value


def _run(marks: Iterable[bool]) -> Value:
    best = now = 0
    for good in marks:
        now = now + 1 if good else 0
        best = max(best, now)
    return best, now


def _on_time(t: Totals) -> Value:
    marks = [(at, True) for g in t.games for at in g.seat.get("turns", [])]
    marks += [(at, False) for g in t.games for at in g.seat.get("late", [])]
    return _run(good for _, good in sorted(marks))


def _in_galician(t: Totals) -> int:
    """Turns played by themselves since they have the game in Galician."""
    if t.gl_since is None:
        return 0
    since = t.gl_since.replace(tzinfo=UTC).timestamp()
    return sum(1 for g in t.games for at in g.seat.get("turns", ()) if at >= since)


def _together(t: Totals) -> int:
    return max(Counter(uid for g in t.games for pid, uid in g.people.items() if uid and pid != g.me).values(), default=0)


def _nemesis(t: Totals) -> int:
    return max(Counter(uid for g in t.games if (uid := g.people.get(g.seat.get("ruined_by") or ""))).values(), default=0)


def _by_two(g: Played) -> bool:
    worth = g.facts.get("worth") or {}
    others = [v for k, v in worth.items() if k != g.me]
    return bool(others) and g.me in worth and worth[g.me] >= 2 * max(others)


def _same_day(t: Totals, g: Played) -> bool:
    return bool(g.started_at and g.finished_at) and t.day(g.started_at) == t.day(g.finished_at)


def _whole_set(sets: Iterable[tuple[int, int]]) -> tuple[int, int]:
    """Of several collections (one for each board or deck), the one that lacks least: got and size."""
    return min(sets, key=lambda s: (s[1] - s[0], -s[0]), default=(0, 0))


def _squares(t: Totals) -> tuple[int, int]:
    boards: dict[str, set[str]] = {}
    sizes: dict[str, int] = {}
    for g in t.games:
        boards.setdefault(g.board["id"], set()).update(g.seat["all"].get("landed", []))
        sizes[g.board["id"]] = g.board["size"]
    return _whole_set((len(v), sizes[k]) for k, v in boards.items())


def _deck(t: Totals) -> tuple[int, int]:
    decks: dict[tuple[str, str], set[str]] = {}
    sizes: dict[tuple[str, str], int] = {}
    for g in t.games:
        for deck, size in g.board["decks"].items():
            decks.setdefault((g.board["id"], deck), set()).update(g.seat["all"].get(f"cards:{deck}", []))
            sizes[g.board["id"], deck] = size
    return _whole_set((len(v), sizes[k]) for k, v in decks.items())


# ---------------------------------------------------------------- the list


@dataclass(frozen=True)
class Def:
    key: str
    value: Callable[[Totals], int | Value]
    levels: tuple[int, ...] = (1,)
    # when the last level is not a fixed number (every board, the whole deck...)
    goals: Callable[[Totals], tuple[int, ...]] | None = None
    fact: str | None = None  # tells when it happened
    secret: bool = False
    less: bool = False  # the fewer the better: a level is reached by getting down to it

    def reached(self, value: int, goal: int) -> bool:
        return 0 < value <= goal if self.less else value >= goal


def _n(key: str, fact: str | None = None, levels: tuple[int, ...] = (1,), secret: bool = False) -> Def:
    fact = fact or key
    return Def(key, lambda t: t.n[fact], levels, fact=fact, secret=secret)


def _t(key: str, fact: str, goal: int) -> Def:
    return Def(key, lambda t: t.top.get(fact, 0), (goal,), fact=fact)


# the squares of the BoyBerry that have an achievement: the lockers, the way into the maze, the dark room and the round bed
LOCKERS, MAZE, DARK_ROOM, ROUND_BED = "s10", "s12", "s20", "s22"


def _berry(key: str, how: Callable[[Played], Any]) -> Def:
    """Only on the BoyBerry board: how many games of it have that."""
    return Def(key, lambda t: sum(1 for g in t.games if g.board["id"] == "boyberry" and how(g)))


def _landed(seat: dict[str, Any]) -> set[str]:
    return set(seat["all"].get("landed", ()))


def _wins(key: str, how: Callable[[Totals, Played], bool]) -> Def:
    return Def(key, lambda t: sum(1 for g in t.wins if how(t, g)))


FAMILIES: dict[str, list[Def]] = {
    "clock": [
        _n("night_owl", "night"),
        Def("late_nights", lambda t: len(t.all.get("nights", ())), (5, 15, 40)),
        _n("rooster", "dawn"),
        _n("siesta", levels=(10,)),
        Def("table_hours", lambda t: t.n["seconds"] // 3600, (5, 25, 100)),
        Def("iron_seat", lambda t: sum(len(g.seat.get("turns", ())) for g in t.games), (1000, 5000, 20_000)),
        _n("at_once"),
        _n("last_minute"),
        Def("on_time", _on_time, (50, 200)),
        Def("feasts", lambda t: len(t.all.get("feasts", ())), (1, 2, 3), fact="feasts"),
    ],
    "bricks": [
        _n("first_deed", "street"),
        _n("whole_street", "group"),
        _n("houses", levels=(10, 50, 200)),
        _n("church"),
        _t("council", "churches", 3),
        _n("flat"),
        _t("transports", "transit", 4),
        _t("utilities", "utility", 2),
        _n("dearest"),
        _n("cheapest"),
        Def("rainbow", lambda t: 9 if t.n["one_of_each"] else t.top.get("colours", 0), (8, 9), fact="colours"),
        _n("landowner", "all_streets"),
        _n("whole_board", "all_board"),
    ],
    "money": [
        _n("rents", "rent", (10_000, 50_000, 200_000)),
        _t("madrid_rent", "top_rent", 1000),
        _t("mattress", "cash", 5000),
        _n("close_win"),
        _n("bargain"),
        _n("trades", levels=(1, 10, 50)),
        _n("gift", "gifts"),
        _t("up_to_the_neck", "mortgaged", 5),
        _n("penniless"),
        _n("round_on_me"),
        _n("big_payment"),
        _n("close_loss"),
        _n("boomerang"),
        _n("church_sold"),
    ],
    "night": [
        _n("streetlights"),
        _n("taxi", levels=(5, 25)),
        _n("first_try"),
        _n("speeding", "three_doubles"),
        _n("tip"),
        _n("bad_night"),
        _n("prayer", "prayers"),
        _n("answered"),
        _n("unanswered"),
        _n("just_visiting", levels=(5, 25)),
        _n("jail_card"),
    ],
    "winning": [
        Def("winner", lambda t: len(t.wins), (1, 10, 50)),
        Def("streak", lambda t: _run(g.won for g in t.over), (3,)),
        _wins("resurrected", lambda t, g: bool(g.seat["n"].get("hopeless"))),
        _wins("thrashing", lambda t, g: _by_two(g)),
        _wins("express", _same_day),
        Def("fast_lane", lambda t: min((g.seat["n"].get("turns", 0) for g in t.wins if g.fought), default=0),
            (60, 40, 25), less=True),
        Def("marathon", lambda t: sum(1 for g in t.over if g.stayed and g.started_at and g.finished_at
                                      and g.finished_at - g.started_at > timedelta(days=30))),
        _wins("machines", lambda t, g: g.bots >= 3),
        _n("ruined", levels=(1, 5, 20)),
        _n("first_out"),
        Def("silver", lambda t: _run(g.second for g in t.over if len(g.people) >= 3), (3,)),
        _wins("minimalist", lambda t, g: not g.seat["n"].get("built")),
        _wins("comeback", lambda t, g: bool(g.seat["n"].get("all_mortgaged"))),
        Def("full_showcase", lambda t: len(t.got - {"full_showcase"}),
            goals=lambda t: (len(BY_KEY) // 2, len(BY_KEY) - 1), levels=(1, 2)),
    ],
    "people": [
        Def("full_table", lambda t: sum(1 for g in t.over if g.stayed and len(g.people) >= 6)),
        Def("inseparable", _together, (10, 50)),
        Def("nemesis", _nemesis, (3,)),
        Def("front_page", lambda t: t.applause, (5,)),
        Def("loyal_reader", lambda t: t.reacted, (50,)),
    ],
    "boards": [
        Def("globetrotter", lambda t: len({g.board["id"] for g in t.over if g.stayed} & set(t.boards)),
            goals=lambda t: (len(t.boards),)),
        Def("tourist", lambda t: _squares(t)[0], goals=lambda t: (_squares(t)[1] or 40,)),
        _n("round_trip"),
        Def("full_deck", lambda t: _deck(t)[0], goals=lambda t: (_deck(t)[1] or 16,)),
        _n("three_transports"),
        Def("doubles", lambda t: max((len(g.seat["all"].get("doubles", [])) for g in t.games), default=0), (6,)),
        _n("free_lap"),
        _n("home_church"),
    ],
    "boyberry": [
        _berry("trakatra", lambda g: g.finished and g.won),
        _berry("with_views", lambda g: g.seat["n"].get("top_level")),
        _berry("after_hours", lambda g: g.seat["n"].get("after")),
        _berry("closet", lambda g: LOCKERS in g.seat["all"].get("bought", ())),
        _berry("overbooking", lambda g: len(g.people) > 1 and all(ROUND_BED in _landed(s) for s in g.facts["seats"].values())),
        _berry("maze", lambda g: g.seat["n"].get("lost_in_maze")),
        _berry("full_route", lambda g: {LOCKERS, MAZE, DARK_ROOM, ROUND_BED} <= _landed(g.seat)),
    ],
    "secret": [
        _n("vip", secret=True),
        _n("six_seven", secret=True),
        _n("new_year", secret=True),
        _n("both_taxes", secret=True),
        _n("no_repairs", secret=True),
        _n("tuesday13", secret=True),
        _n("lottery", secret=True),
        _n("samain", secret=True),
        _n("palindrome", secret=True),
        _n("team_trakatra", "encounters", (1, 3, 10), secret=True),
        _n("tipsy", "drinks", (1, 3, 5), secret=True),
        Def("in_galician", _in_galician, (50, 500), secret=True),
    ],
}
BY_KEY = {d.key: d for defs in FAMILIES.values() for d in defs}
FAMILY_OF = {d.key: family for family, defs in FAMILIES.items() for d in defs}

# what some of them give besides the medal: kind, name, and the achievement and level that give it
PRIZES: dict[tuple[str, int], tuple[str, str]] = {
    ("night_owl", 1): ("cover", "farolas"),
    ("rainbow", 1): ("cover", "arcoiris"),
    ("feasts", 1): ("cover", "fogueiras"),
    ("globetrotter", 1): ("cover", "mapamundi"),
    ("council", 1): ("cover", "catedral"),
    ("winner", 3): ("frame", "gold"),
    ("streak", 1): ("frame", "flames"),
    ("whole_board", 1): ("frame", "board"),
    ("table_hours", 3): ("frame", "clock"),
    ("prayer", 1): ("title", "believer"),
    ("landowner", 1): ("title", "landlord"),
    ("bad_night", 1): ("title", "lost_soul"),
    ("late_nights", 3): ("title", "night_person"),
    ("vip", 1): ("title", "vip"),
    ("overbooking", 1): ("cover", "boyberry"),
    ("closet", 1): ("cover", "cortina"),
    ("trakatra", 1): ("frame", "neon"),
    ("after_hours", 1): ("title", "after"),
    ("team_trakatra", 3): ("title", "team_trakatra"),
    ("tipsy", 3): ("title", "tipsy"),
}


def _value(d: Def, t: Totals) -> Value:
    v = d.value(t)
    return v if isinstance(v, tuple) else _best(v)


def _goals(d: Def, t: Totals) -> tuple[int, ...]:
    return d.goals(t) if d.goals else d.levels


# ---------------------------------------------------------------- reading the games (worker)


def _behind() -> Any:
    """Games with something that has not been read yet."""
    return and_(Game.status.in_(STARTED), COUNTS,
                or_(GameFeats.game_id.is_(None), GameFeats.version != Game.version, GameFeats.rev != REV))


def read_games(db: Session, limit: int = 10) -> int:
    """Read what has happened in a few games, and write down what their players have reached.
    Commits after each game; a second worker doing the same at once gives way."""
    ids = list(db.scalars(select(Game.id).outerjoin(GameFeats, GameFeats.game_id == Game.id)
                          .where(_behind()).order_by(Game.id).limit(limit)))
    db.commit()
    people: set[int] = set()
    for game_id in ids:
        try:
            people |= _read_game(db, game_id)
            db.commit()
        except IntegrityError:
            db.rollback()
    waiting = exists().where(GameParticipant.user_id == User.id, GameParticipant.game_id == Game.id,
                             Game.id.in_(select(Game.id).outerjoin(GameFeats, GameFeats.game_id == Game.id).where(_behind())))
    for user in db.scalars(select(User).where(or_(User.id.in_(people), User.feats_rev != REV), ~waiting).limit(50)).all():
        try:
            write_down(db, user)
            db.commit()
        except IntegrityError:
            db.rollback()
    return len(ids)


def _read_game(db: Session, game_id: int) -> set[int]:
    game = db.scalar(select(Game).where(Game.id == game_id).options(defer(Game.state)))
    if game is None or not game.board_snapshot:
        return set()
    row = db.get(GameFeats, game_id, with_for_update=True)
    if row is None:
        row = GameFeats(game_id=game_id, rev=0, version=0, seq=0, data={})
        db.add(row)
    fresh = row.rev != REV
    facts = new_facts(game.settings or {}) if fresh else copy.deepcopy(row.data)
    last = 0 if fresh else row.seq
    zones = {p.engine_id: p.user.timezone for p in game.participants if p.user}
    events = db.execute(select(GameEvent.seq, GameEvent.kind, GameEvent.payload, GameEvent.auto, GameEvent.created_at)
                        .where(GameEvent.game_id == game_id, GameEvent.seq > last).order_by(GameEvent.seq)).all()
    try:
        row.data = fold(facts, game.board_snapshot, [Ev(k, p, a, at) for _, k, p, a, at in events], zones)
    except Exception:  # one odd game must not stop the rest: it counts for nothing until the next REV
        log.exception("could not read game %s", game_id)
        row.data = {}
    row.seq = events[-1][0] if events else last
    row.version, row.rev = game.version, REV
    db.flush()
    return {p.user_id for p in game.participants if p.user_id}


# ---------------------------------------------------------------- how far somebody is


def totals(db: Session, user: User) -> Totals:
    seats = {p.game_id: p for p in db.scalars(select(GameParticipant).join(Game, Game.id == GameParticipant.game_id)
                                              .where(GameParticipant.user_id == user.id, Game.status.in_(STARTED), COUNTS))}
    people: dict[int, list[GameParticipant]] = {}
    for p in db.scalars(select(GameParticipant).where(GameParticipant.game_id.in_(seats))) if seats else ():
        people.setdefault(p.game_id, []).append(p)
    games = []
    for gid, st, winner, started, finished, facts in db.execute(
        select(Game.id, Game.status, Game.winner_participant_id, Game.started_at, Game.finished_at, GameFeats.data)
        .join(GameFeats, GameFeats.game_id == Game.id).where(Game.id.in_(seats))
    ) if seats else ():
        me = seats[gid]
        seat = (facts.get("seats") or {}).get(me.engine_id)
        if seat is None:
            continue
        games.append(Played(gid, facts["board"], seat, me.engine_id, facts, st == "finished" and "end" in facts,
                            winner == me.id, started, finished, {p.engine_id: p.user_id for p in people[gid]},
                            sum(1 for p in people[gid] if p.is_bot)))
    return Totals(
        games, ZoneInfo(user.timezone), list_boards(get_settings().config_dir),
        reacted=db.scalar(select(func.count()).select_from(NewsReaction).where(NewsReaction.user_id == user.id)) or 0,
        applause=_applause(db, user, seats),
        got=set(db.scalars(select(Achievement.key).where(Achievement.user_id == user.id))),
        gl_since=user.gl_since,
    )


def _applause(db: Session, user: User, seats: dict[int, GameParticipant]) -> int:
    """The most reactions, of other people, that a piece of news about this person has had."""
    from .home import star_of  # noqa: PLC0415 - home tells the achievements

    best = db.scalar(
        select(func.count()).select_from(NewsReaction).join(Achievement, Achievement.id == NewsReaction.achievement_id)
        .where(Achievement.user_id == user.id, NewsReaction.user_id != user.id)
        .group_by(NewsReaction.achievement_id).order_by(func.count().desc()).limit(1)) or 0
    if seats:
        count = func.count().label("n")
        rows = db.execute(
            select(NewsReaction.event_id, count).join(GameEvent, GameEvent.id == NewsReaction.event_id)
            .where(GameEvent.game_id.in_(seats), NewsReaction.user_id != user.id)
            .group_by(NewsReaction.event_id).order_by(count.desc()).limit(50)).all()
        events = {e.id: e for e in db.scalars(select(GameEvent).where(GameEvent.id.in_([r[0] for r in rows])))} if rows else {}
        best = max([best, *(n for eid, n in rows if star_of(events[eid]) == seats[events[eid].game_id].engine_id)])
    return best


def write_down(db: Session, user: User, only: tuple[str, ...] | None = None) -> list[Achievement]:
    """Write down the levels reached since the last time. Does not commit."""
    quiet = user.feats_rev != REV and only is None
    t = totals(db, user)
    have = {(a.key, a.level) for a in db.scalars(select(Achievement).where(Achievement.user_id == user.id))}
    new = []
    # the last ones to look at are those that count the others
    for d in sorted(BY_KEY.values(), key=lambda d: d.key == "full_showcase"):
        if only and d.key not in only and d.key != "full_showcase":
            continue
        best = _value(d, t)[0]
        for level, goal in enumerate(_goals(d, t), 1):
            if not d.reached(best, goal) or (d.key, level) in have:
                continue
            when, detail = _moment(d, t, level)
            row = Achievement(user_id=user.id, key=d.key, level=level, quiet=quiet, happened_at=when, detail=detail,
                              reached_at=utcnow())
            db.add(row)
            new.append(row)
            t.got.add(d.key)
    if only is None:
        user.feats_rev = REV
    db.flush()
    return new


def _moment(d: Def, t: Totals, level: int) -> tuple[datetime | None, dict[str, Any] | None]:
    """When it happened, if the facts say so, and the detail worth telling."""
    if not d.fact or d.fact not in t.first or level > 1 or (d.levels[0] > 1 and d.key not in ("rainbow",)):
        return None, None
    at, seat = t.first[d.fact]
    detail = None
    if d.key == "night_owl":
        detail = {"time": seat["at"].get("night_hour")}
    if d.key == "palindrome":
        detail = {"cash": seat["at"].get("palindrome_cash")}
    return datetime.fromisoformat(at), detail


# ---------------------------------------------------------------- the page, and claiming


def _prize(key: str, level: int) -> dict[str, Any] | None:
    prize = PRIZES.get((key, level))
    return {"kind": prize[0], "id": prize[1]} if prize else None


def page(db: Session, user: User) -> dict[str, Any]:
    t = totals(db, user)
    rows: dict[str, dict[int, Achievement]] = {}
    for a in db.scalars(select(Achievement).where(Achievement.user_id == user.id).order_by(Achievement.id)):
        rows.setdefault(a.key, {})[a.level] = a
    families = []
    for family, defs in FAMILIES.items():
        items = []
        for d in defs:
            mine = rows.get(d.key, {})
            if d.secret and not mine:
                items.append({"key": None, "secret": True})  # not even its name leaves the server
                continue
            best, now = _value(d, t)
            goals = _goals(d, t)
            level = max(mine, default=0)
            first = mine.get(1)
            items.append({
                "key": d.key, "secret": d.secret, "goals": goals, "level": level,
                "value": best if d.less else min(now if level < len(goals) else best, goals[-1]),
                "less": d.less,
                "claim": sorted(lv for lv, a in mine.items() if a.claimed_at is None),
                "prizes": [p for lv in range(1, len(goals) + 1) if (p := _prize(d.key, lv)) and p.update(level=lv) is None],
                "at": first.happened_at.isoformat() if first and first.happened_at else None,
                "detail": first.detail if first else None,
            })
        families.append({"id": family, "items": items})
    return {
        "total": len(BY_KEY), "got": len(set(rows) & set(BY_KEY)), "families": families,
        "reading": user.feats_rev != REV,  # the games of before are still being read
        "wear": wear(db, user),
    }


def almost(db: Session, user: User) -> list[dict[str, Any]]:
    """«Te falta poco»: the ones with a count that are at least half way, nearest first."""
    t = totals(db, user)
    have = {(k, lv) for k, lv in db.execute(select(Achievement.key, Achievement.level).where(Achievement.user_id == user.id))}
    found = []
    for d in BY_KEY.values():
        if d.secret or d.less:
            continue
        now = _value(d, t)[1]
        for level, goal in enumerate(_goals(d, t), 1):
            if (d.key, level) in have:
                continue
            if goal > 1 and now * 2 >= goal and now < goal:
                found.append({"key": d.key, "value": now, "goal": goal})
            break
    return sorted(found, key=lambda a: -a["value"] / a["goal"])[:ALMOST]


def to_claim(db: Session, user: User) -> int:
    """How many wait to be claimed, for the menu."""
    return db.scalar(select(func.count(func.distinct(Achievement.key))).where(
        Achievement.user_id == user.id, Achievement.claimed_at.is_(None))) or 0


def claim(db: Session, user: User, keys: list[str] | None) -> list[dict[str, Any]]:
    """Take what is waiting (all of it without `keys`) and tell the prizes that came with it."""
    rows = list(db.scalars(select(Achievement).where(Achievement.user_id == user.id, Achievement.claimed_at.is_(None))
                           .order_by(Achievement.id).with_for_update()))
    rows = [a for a in rows if keys is None or a.key in keys]
    if keys and not rows:
        raise error("nothing_to_claim", status.HTTP_409_CONFLICT)
    now = utcnow()
    for a in rows:
        a.claimed_at = now
    db.flush()
    return [p for a in rows if (p := _prize(a.key, a.level))]


def owned(db: Session, user: User) -> set[tuple[str, str]]:
    return {PRIZES[k, lv] for k, lv in db.execute(select(Achievement.key, Achievement.level).where(
        Achievement.user_id == user.id, Achievement.claimed_at.is_not(None))) if (k, lv) in PRIZES}


def wear(db: Session, user: User) -> dict[str, Any]:
    mine = owned(db, user)
    return {
        "cover": user.cover, "frame": user.frame, "title": user.title, "showcase": user.showcase or [],
        "covers": sorted(n for k, n in mine if k == "cover"),
        "frames": sorted(n for k, n in mine if k == "frame"),
        "titles": sorted(n for k, n in mine if k == "title"),
    }


def put_on(db: Session, user: User, kind: str, name: str | None) -> None:
    """Wear a prize, or take it off with None. Only your own."""
    if name and (kind, name) not in owned(db, user):
        raise error("prize_not_yours", status.HTTP_403_FORBIDDEN)
    setattr(user, kind, name or None)


def set_showcase(db: Session, user: User, keys: list[str]) -> None:
    keys = list(dict.fromkeys(keys))
    have = set(db.scalars(select(Achievement.key).where(Achievement.user_id == user.id, Achievement.claimed_at.is_not(None))))
    if len(keys) > SHOWCASE or not set(keys) <= have:
        raise error("prize_not_yours", status.HTTP_403_FORBIDDEN)
    user.showcase = keys or None


def medals(db: Session, user: User, viewer: User) -> dict[str, Any]:
    """The ones somebody has claimed, for their profile. The secret ones that the viewer does not have
    are there without their name."""
    levels: dict[str, int] = {}
    order: list[str] = []
    for a in db.scalars(select(Achievement).where(Achievement.user_id == user.id, Achievement.claimed_at.is_not(None))
                        .order_by(Achievement.claimed_at.desc(), Achievement.id.desc())):
        if a.key in BY_KEY:
            levels[a.key] = max(a.level, levels.get(a.key, 0))
            if a.key not in order:
                order.append(a.key)
    known = known_secrets(db, viewer)
    chosen = [k for k in user.showcase or [] if k in levels] or order[:SHOWCASE]

    def told(key: str) -> dict[str, Any]:
        hide = BY_KEY[key].secret and key not in known
        return {"key": None if hide else key, "secret": BY_KEY[key].secret, "level": levels[key],
                "of": None if hide else len(BY_KEY[key].levels), "family": FAMILY_OF[key]}

    return {"count": len(levels), "total": len(BY_KEY), "showcase": [told(k) for k in chosen],
            "all": [told(k) for k in BY_KEY if k in levels]}


def known_secrets(db: Session, user: User) -> set[str]:
    return set(db.scalars(select(Achievement.key).where(
        Achievement.user_id == user.id, Achievement.key.in_([k for k, d in BY_KEY.items() if d.secret]))))


# ---------------------------------------------------------------- the account


def forget(db: Session, user: User) -> None:
    mine = select(Achievement.id).where(Achievement.user_id == user.id)
    db.execute(delete(NewsReaction).where(NewsReaction.achievement_id.in_(mine)))
    db.execute(delete(Achievement).where(Achievement.user_id == user.id))


def export(db: Session, user: User) -> list[dict[str, Any]]:
    return [{"achievement": a.key, "level": a.level, "reached_at": a.reached_at.isoformat(),
             "happened_at": a.happened_at.isoformat() if a.happened_at else None,
             "claimed_at": a.claimed_at.isoformat() if a.claimed_at else None}
            for a in db.scalars(select(Achievement).where(Achievement.user_id == user.id).order_by(Achievement.id))]
