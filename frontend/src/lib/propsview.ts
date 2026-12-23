/*
 * The other ways to look at your properties (#184): what each one charges now, and each group with
 * what you have, what you lack and who has it. Pure functions; the same rules as the engine
 * (ptaspoly_engine/rent.py).
 */
import { tradeable } from './trade';
import type { Board, GameState, Group, Square } from './types';

export type PropsView = 'list' | 'deeds' | 'cards' | 'table';
export const PROPS_VIEWS: PropsView[] = ['list', 'deeds', 'cards', 'table'];

/** What a visit pays today: an amount, or how many times the dice (utilities). Nothing if mortgaged. */
export function rentNow(board: Board, state: GameState, square: Square): { amount: number } | { times: number } | null {
  const prop = state.properties[square.id];
  if (!prop?.owner || prop.mortgaged) return null;
  const owned = (list: Square[]) => list.filter((s) => state.properties[s.id]?.owner === prop.owner).length;
  if (square.type === 'street' && square.rents) {
    if (prop.level > 0) return { amount: square.rents[prop.level] };
    const streets = board.squares.filter((s) => s.type === 'street' && s.group === square.group);
    return { amount: square.rents[0] * (owned(streets) === streets.length ? 2 : 1) };
  }
  const n = owned(board.squares.filter((s) => s.type === square.type));
  if (square.type === 'transit' && square.rents) return { amount: square.rents[Math.min(n, square.rents.length) - 1] };
  if (square.type === 'utility' && square.multipliers) return { times: square.multipliers[Math.min(n, square.multipliers.length) - 1] };
  return null;
}

export type PropItem = {
  square: Square;
  level: number;
  mortgaged: boolean;
  /** engine id of whoever has it, if it is not you; null when it is yours or free */
  other: string | null;
  mine: boolean;
  /** it is someone else's and could change hands in a trade now */
  tradeable: boolean;
};
export type PropGroup = {
  key: string;
  group: Group | null;
  kind: 'street' | 'transit' | 'utility';
  items: PropItem[];
  have: number;
  complete: boolean;
  mortgaged: number;
};

/** The groups in which `player` has something, in board order: colours, then transport, then services. */
export function propGroups(board: Board, state: GameState, player: string | null): PropGroup[] {
  if (!player) return [];
  const can = new Map<string, Set<string>>();
  const sellable = (owner: string, id: string) => {
    if (!can.has(owner)) can.set(owner, new Set(tradeable(board, state, owner).map((s) => s.id)));
    return can.get(owner)!.has(id);
  };
  const sets: { key: string; group: Group | null; kind: PropGroup['kind']; squares: Square[] }[] = [
    ...board.groups.map((group) => ({ key: group.id, group, kind: 'street' as const, squares: board.squares.filter((s) => s.type === 'street' && s.group === group.id) })),
    ...(['transit', 'utility'] as const).map((kind) => ({ key: kind, group: null, kind, squares: board.squares.filter((s) => s.type === kind) }))
  ];
  return sets
    .map(({ squares, ...set }) => {
      const items = squares.map((square): PropItem => {
        const p = state.properties[square.id];
        const mine = p?.owner === player;
        const other = p?.owner && !mine ? p.owner : null;
        return { square, level: p?.level ?? 0, mortgaged: !!p?.mortgaged, mine, other, tradeable: !!other && sellable(other, square.id) };
      });
      const have = items.filter((i) => i.mine).length;
      return { ...set, items, have, complete: have === items.length, mortgaged: items.filter((i) => i.mine && i.mortgaged).length };
    })
    .filter((g) => g.have > 0);
}
