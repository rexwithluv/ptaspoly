/*
 * Trades (#183): what can change hands, how to show it, and what a trade does to the colour groups.
 * Pure functions: the board, the game state and the two sides of the offer in, plain data out.
 */
import type { Board, GameState, Group, Square, TradeSide } from './types';

/** Properties `engineId` can trade: theirs, with no buildings anywhere in their colour group. */
export function tradeable(board: Board, state: GameState, engineId: string): Square[] {
  return board.squares.filter((sq) => {
    const prop = state.properties[sq.id];
    if (!prop || prop.owner !== engineId) return false;
    if (!sq.group) return true;
    return board.squares.filter((x) => x.group === sq.group).every((x) => !state.properties[x.id]?.level);
  });
}

export type SquareGroup = { key: string; group: Group | null; kind: 'street' | 'transit' | 'utility'; squares: Square[] };

/** `squares` grouped as on the board: the colour groups in order, then transport, then services. */
export function groupedSquares(board: Board, squares: Square[]): SquareGroup[] {
  const ids = new Set(squares.map((s) => s.id));
  const pick = (f: (s: Square) => boolean) => board.squares.filter((s) => ids.has(s.id) && f(s));
  const out: SquareGroup[] = [];
  for (const group of board.groups) {
    const list = pick((s) => s.group === group.id);
    if (list.length) out.push({ key: group.id, group, kind: 'street', squares: list });
  }
  for (const kind of ['transit', 'utility'] as const) {
    const list = pick((s) => s.type === kind && !s.group);
    if (list.length) out.push({ key: kind, group: null, kind, squares: list });
  }
  return out;
}

export type TradeHint =
  /** after the trade you own the whole group */
  | { kind: 'you_complete'; group: Group }
  /** after the trade the other player owns the whole group */
  | { kind: 'they_complete'; group: Group }
  /** you owned the whole group and would not any more */
  | { kind: 'you_break'; group: Group };

/** What the trade does to the colour groups it touches, for `me` giving `give` to `them` and getting `receive`. */
export function tradeHints(board: Board, state: GameState, me: string, them: string, give: TradeSide, receive: TradeSide): TradeHint[] {
  const before = (id: string) => state.properties[id]?.owner ?? null;
  const after = (id: string) => (give.squares.includes(id) ? them : receive.squares.includes(id) ? me : before(id));
  const touched = new Set(
    [...give.squares, ...receive.squares].map((id) => board.squares.find((s) => s.id === id)?.group).filter((g): g is string => !!g)
  );
  const hints: TradeHint[] = [];
  for (const group of board.groups) {
    if (!touched.has(group.id)) continue;
    const streets = board.squares.filter((s) => s.type === 'street' && s.group === group.id);
    const whole = (who: string, owner: (id: string) => string | null) => streets.length > 0 && streets.every((s) => owner(s.id) === who);
    if (!whole(me, before) && whole(me, after)) hints.push({ kind: 'you_complete', group });
    if (!whole(them, before) && whole(them, after)) hints.push({ kind: 'they_complete', group });
    if (whole(me, before) && !whole(me, after)) hints.push({ kind: 'you_break', group });
  }
  return hints;
}
