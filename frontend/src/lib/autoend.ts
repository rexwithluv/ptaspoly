/*
 * «Terminar el turno solo» (Ajustes): when nothing is left to decide the turn ends by itself, after a
 * short countdown. It looks at how the game stands, not at what you did last: so it also comes after
 * buying, paying a debt, reading a card or opening the game again, not only right after the dice.
 */
import type { GameState } from './types';

export const AUTO_END_SECONDS = 3;

/** You have rolled, nothing is owed or on offer, and all you can do to go on is to end the turn. */
export function nothingLeft(state: Pick<GameState, 'phase' | 'extra_roll' | 'debt' | 'pending_buy'>, allowed: ReadonlySet<string>): boolean {
  return state.phase === 'manage' && !state.extra_roll && !state.debt && !state.pending_buy && allowed.has('end_turn') && !allowed.has('roll');
}

/** What you do to finish a turn's throw. Anything else (building, mortgaging...) is running your properties: that turn you end yourself. */
const FINISHING = new Set(['roll', 'pay_jail_fine', 'use_jail_card', 'buy', 'decline', 'pay_debt', 'go_streetlights', 'pick_streetlight', 'pray', 'decline_prayer', 'end_turn']);
export const takesOver = (action: string, state: Pick<GameState, 'phase'>) => state.phase === 'manage' && !FINISHING.has(action);

/** The turn you said you would end yourself: remembered in this window, so opening the game again does not start the countdown. */
const key = (game: string) => `ptaspoly:own-end:${game}`;
export function endsByHand(game: string): number | null {
  try { const n = sessionStorage.getItem(key(game)); return n === null ? null : +n; } catch { return null; }
}
export function endByHand(game: string, turn: number) {
  try { sessionStorage.setItem(key(game), String(turn)); } catch { /* it lasts while the page is open */ }
}
