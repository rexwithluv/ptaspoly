/*
 * What somebody is still making in a game (a trade, a message) and has not sent yet. The tabs of a game
 * take their forms away when you go and look at the board, so it is kept here meanwhile: in this window,
 * and until it is sent or cancelled. The message for the mailbox too, under «me».
 */
import type { FeedbackKind } from './feedback';
import type { TradeSide } from './types';

export type UnsentTrade =
  | { kind: 'new'; target: number | null; give: TradeSide; receive: TradeSide; note: string; step: number }
  | { kind: 'counter'; offer: string; get: TradeSide; give: TradeSide; note: string };
type What = { trade: UnsentTrade; message: string; feedback: { kind: FeedbackKind; text: string } };

const key = (what: keyof What, game: string) => `ptaspoly:unsent:${what}:${game}`;

export function unsent<K extends keyof What>(what: K, game: string): What[K] | null {
  try { return JSON.parse(sessionStorage.getItem(key(what, game)) ?? 'null') as What[K] | null; } catch { return null; }
}

export function keepUnsent<K extends keyof What>(what: K, game: string, value: What[K] | null) {
  try {
    if (value) sessionStorage.setItem(key(what, game), JSON.stringify(value));
    else sessionStorage.removeItem(key(what, game));
  } catch { /* it will only last while the form is there */ }
}

/** One side of a kept trade, with what its owner still has: meanwhile the game may have gone on. */
export function stillThere(side: TradeSide, has: { squares: string[]; cash: number; jail_cards: number }): TradeSide {
  return {
    squares: side.squares.filter((id) => has.squares.includes(id)),
    cash: Math.min(side.cash, Math.max(0, has.cash)),
    jail_cards: Math.min(side.jail_cards, has.jail_cards)
  };
}
