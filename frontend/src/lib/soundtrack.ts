/*
 * Which piece of background music plays: the board's own, or the one of the moment while it
 * lasts. If the administration has uploaded tracks for that moment of the board, those
 * (jukebox.ts) instead. Pure functions (no audio here): music-engine.ts makes the sound, music.ts plays it.
 */
import type { TrackId } from './music-engine';
import type { Game } from './types';

/** the moments with a piece of their own, in the order they win when several happen at once */
export const MOMENTS = ['end', 'auction', 'pray', 'my_night', 'jail', 'night'] as const;
export type Moment = (typeof MOMENTS)[number];

/** the piece of each moment, unless the board brings its own */
const MOMENT_TRACK: Record<Moment, TrackId> = {
  end: 'end',
  auction: 'auction',
  pray: 'pray',
  my_night: 'night',
  jail: 'jail',
  night: 'night'
};

/**
 * Each board's music (by board id). A new board adds a line here: its piece, and the moments it
 * plays its own way, if any. A board not listed sounds like the default one.
 */
export const BOARD_MUSIC: Record<string, { track: TrackId; moments?: Partial<Record<Moment, TrackId>> }> = {
  default: { track: 'tui' }, // Diócesis Tui-Vigo
  usc: { track: 'usc' }, // Campus USC
  // BoyBerry: its perreo, and each moment in the same mood
  boyberry: { track: 'boyberry', moments: { end: 'bb_end', auction: 'bb_auction', pray: 'bb_pray', my_night: 'bb_night', jail: 'bb_jail', night: 'bb_night' } }
};
const FALLBACK = BOARD_MUSIC.default;

/** the piece outside the games: home, the menus and a lobby still waiting */
export const MENU_TRACK: TrackId = 'menu';

/** what is going on, for whoever looks at the game */
export type Situation = {
  /** the end screen */
  finished: boolean;
  /** an auction is open and you have not answered yet (bidding or passing) */
  auction: boolean;
  /** you are praying («Perdón divino»): confessing, or waiting for an answer */
  praying: boolean;
  /** you are in jail («Cruising») */
  jailed: boolean;
  /** «Noche de farolas» going on: yours, someone else's, or none */
  night: 'mine' | 'other' | null;
};

/**
 * Priority: end > auction > praying > your own night > jail > someone else's night > board.
 * The end concerns everyone, and an auction waiting for your answer is in a hurry. Then what happens to you, the
 * rarest and most pressing first: a prayer is once per game and decides whether you go broke; your
 * own night out is a few seconds of your turn, even if you happen to be in jail; jail lasts some
 * turns. Someone else's night out is the game's moment, heard while nothing of yours is going on.
 */
export function momentOf(s: Situation): Moment | null {
  if (s.finished) return 'end';
  if (s.auction) return 'auction';
  if (s.praying) return 'pray';
  if (s.night === 'mine') return 'my_night';
  if (s.jailed) return 'jail';
  if (s.night === 'other') return 'night';
  return null;
}

/** the piece for this board and situation; null when there is no game on screen */
export function trackFor(boardId: string | null | undefined, s: Situation | null): TrackId | null {
  if (!s) return null;
  const music = (boardId && BOARD_MUSIC[boardId]) || FALLBACK;
  const moment = momentOf(s);
  if (!moment) return music.track;
  return music.moments?.[moment] ?? MOMENT_TRACK[moment];
}

/** where a track can be uploaded (v3.1), in the order of the panel: the game as such, and the moments (a night is one, whoever's it is) */
export const UPLOAD_MOMENTS = ['game', 'auction', 'jail', 'pray', 'night', 'end'] as const;
export type UploadMoment = (typeof UPLOAD_MOMENTS)[number];

/** the board's uploaded tracks for what is going on; none: the game's own piece plays */
export function songsFor(tracks: { id: number; moment: UploadMoment }[], s: Situation | null): number[] {
  if (!s) return [];
  const moment = momentOf(s) ?? 'game';
  return tracks.filter((x) => x.moment === (moment === 'my_night' ? 'night' : moment)).map((x) => x.id);
}

/** the situation of a game for the player `myId` (null for someone only looking, as the administration) */
export function situationOf(game: Pick<Game, 'status' | 'state' | 'auctions'> | null, myId: string | null): Situation | null {
  // the lobby is not the game yet: no music until it starts
  if (!game || !game.state || game.status === 'lobby') return null;
  const gs = game.state;
  const active = game.status === 'active';
  const me = myId ? gs.players.find((p) => p.id === myId) ?? null : null;
  const prayer = gs.prayer;
  return {
    finished: game.status === 'finished',
    auction: active && !!me && !me.bankrupt && (game.auctions ?? []).some((a) => a.my_bid == null),
    praying: active && !!me && !!prayer && prayer.player === me.id && (prayer.status === 'offered' || prayer.status === 'praying'),
    jailed: active && !!me && me.in_jail && !me.bankrupt,
    night: active && gs.phase === 'streetlights' ? (me && gs.players[gs.current]?.id === me.id ? 'mine' : 'other') : null
  };
}
