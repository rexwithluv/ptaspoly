/*
 * What helps to decide on a square that is up for grabs (buying it or bidding for it), and the
 * maths of the bid card. Pure functions: the same rules as the engine (ptaspoly_engine/rent.py).
 */
import type { Board, GameState } from './types';

export type SquareHint =
  /** with this street you own its whole colour group */
  | { kind: 'you_complete'; group: string }
  /** someone else owns the rest of the group: this street would complete it for them */
  | { kind: 'other_completes'; group: string; who: string }
  /** a street's rent without houses, alone and with the whole group (base rent doubles) */
  | { kind: 'rent'; base: number; group: number }
  /** transport: how many you would own, and the rent per visit then */
  | { kind: 'transit'; n: number; rent: number }
  /** services: how many you would own, and the dice multiplier then */
  | { kind: 'utility'; n: number; mult: number };

/** Hints about `squareId` for the player `me` (an engine id), most important first. */
export function squareHints(board: Board, state: GameState, me: string | null, squareId: string): SquareHint[] {
  const square = board.squares.find((s) => s.id === squareId);
  if (!square || !me) return [];
  const owner = (id: string) => state.properties[id]?.owner ?? null;
  const hints: SquareHint[] = [];
  if (square.type === 'street' && square.group) {
    const others = board.squares.filter((s) => s.group === square.group && s.id !== square.id);
    const owners = new Set(others.map((s) => owner(s.id)));
    if (others.length && owners.size === 1) {
      const [who] = owners;
      if (who === me) hints.push({ kind: 'you_complete', group: square.group });
      else if (who) hints.push({ kind: 'other_completes', group: square.group, who });
    }
    if (square.rents?.length) hints.push({ kind: 'rent', base: square.rents[0], group: square.rents[0] * 2 });
  } else if (square.type === 'transit' && square.rents?.length) {
    const n = board.squares.filter((s) => s.type === 'transit' && s.id !== square.id && owner(s.id) === me).length + 1;
    hints.push({ kind: 'transit', n, rent: square.rents[Math.min(n, square.rents.length) - 1] });
  } else if (square.type === 'utility' && square.multipliers?.length) {
    const n = board.squares.filter((s) => s.type === 'utility' && s.id !== square.id && owner(s.id) === me).length + 1;
    hints.push({ kind: 'utility', n, mult: square.multipliers[Math.min(n, square.multipliers.length) - 1] });
  }
  return hints;
}

export type QuickBid = { amount: number; what: 'half' | 'price' | 'above' | 'all' };

/** The big buttons of the bid card: half the price, the price, a bit above (+20 %, to 10) and
 *  everything you have. Only those you can afford and that reach the minimum; no repeats. */
export function quickBids(price: number, cash: number, min: number): QuickBid[] {
  const round10 = (n: number) => Math.round(n / 10) * 10;
  const out: QuickBid[] = [];
  const add = (amount: number, what: QuickBid['what']) => {
    if (amount >= min && amount <= cash && !out.some((q) => q.amount === amount)) out.push({ amount, what });
  };
  if (price > 0) {
    add(Math.round(price / 2), 'half');
    add(price, 'price');
    add(round10(price * 1.2), 'above');
  }
  add(cash, 'all');
  return out;
}

export type BidProblem = 'empty' | 'too_low' | 'too_high' | null;

/** What is wrong with what was typed in the bid field (null: it can be sent). */
export function bidCheck(typed: string, min: number, cash: number): { value: number; problem: BidProblem } {
  const digits = typed.replace(/\D/g, '');
  const value = digits ? Number(digits) : 0;
  if (!digits) return { value, problem: 'empty' };
  if (value < min) return { value, problem: 'too_low' };
  if (value > cash) return { value, problem: 'too_high' };
  return { value, problem: null };
}

/** One step of the − / + buttons (and the arrow keys), kept between the minimum and your cash. */
export function stepBid(value: number, delta: number, min: number, cash: number): number {
  return Math.max(min, Math.min(cash, (Number.isFinite(value) ? value : 0) + delta));
}

/**
 * The order of the open auctions (#311): the ones you have not answered first (passing is an
 * answer too), and each group as their squares come on the board.
 */
export function sortAuctions<T extends { square: string; my_bid: unknown }>(auctions: T[], squares: { id: string }[]): T[] {
  const place = new Map(squares.map((s, i) => [s.id, i]));
  const at = (a: T) => place.get(a.square) ?? squares.length;
  return [...auctions].sort((a, b) => Number(a.my_bid != null) - Number(b.my_bid != null) || at(a) - at(b));
}
