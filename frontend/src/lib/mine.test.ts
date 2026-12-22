import { describe, expect, it } from 'vitest';
import { groupTally, kindTally } from './mine';
import { loadBoards } from './testing/boards';
import type { Board, GameState } from './types';

const boards = loadBoards();
const state = (board: Board, props: Record<string, { owner: string; mortgaged?: boolean }>): GameState =>
  ({
    properties: Object.fromEntries(
      board.squares.filter((s) => s.price).map((s) => [s.id, { owner: props[s.id]?.owner ?? null, level: 0, mortgaged: !!props[s.id]?.mortgaged }])
    )
  }) as unknown as GameState;
const streetsOf = (board: Board, size: number) => {
  const g = board.groups.find((g) => board.squares.filter((s) => s.type === 'street' && s.group === g.id).length === size)!;
  return { g, ids: board.squares.filter((s) => s.type === 'street' && s.group === g.id).map((s) => s.id) };
};

describe('groupTally (#151)', () => {
  const board = boards.default;
  it('nothing when you own nothing, or for nobody', () => {
    expect(groupTally(board, state(board, {}), 'me')).toEqual([]);
    expect(groupTally(board, state(board, {}), null)).toEqual([]);
  });
  it('two of three: which ones are yours, in board order', () => {
    const { g, ids } = streetsOf(board, 3);
    const [t] = groupTally(board, state(board, { [ids[0]]: { owner: 'me' }, [ids[2]]: { owner: 'me' }, [ids[1]]: { owner: 'bea' } }), 'me');
    expect(t.group.id).toBe(g.id);
    expect([t.have, t.total, t.complete]).toEqual([2, 3, false]);
    expect(t.streets.map((s) => s.mine)).toEqual([true, false, true]);
  });
  it('a whole group is complete, and mortgaged streets are counted', () => {
    const { ids } = streetsOf(board, 2);
    const [t] = groupTally(board, state(board, { [ids[0]]: { owner: 'me' }, [ids[1]]: { owner: 'me', mortgaged: true } }), 'me');
    expect([t.have, t.total, t.complete, t.mortgaged]).toEqual([2, 2, true, 1]);
  });
  it('someone else\'s mortgage is not yours', () => {
    const { ids } = streetsOf(board, 3);
    const [t] = groupTally(board, state(board, { [ids[0]]: { owner: 'me' }, [ids[1]]: { owner: 'bea', mortgaged: true } }), 'me');
    expect(t.mortgaged).toBe(0);
  });
  it('groups come in board order; transport and services are not groups', () => {
    const owned = Object.fromEntries(board.squares.filter((s) => s.price).map((s) => [s.id, { owner: 'me' }]));
    const all = groupTally(board, state(board, owned), 'me');
    expect(all.map((t) => t.group.id)).toEqual(board.groups.map((g) => g.id));
    expect(all.every((t) => t.complete)).toBe(true);
  });
  it('works on every board', () => {
    for (const b of Object.values(boards)) {
      const first = b.squares.find((s) => s.type === 'street')!;
      expect(groupTally(b, state(b, { [first.id]: { owner: 'me' } }), 'me')).toHaveLength(1);
    }
  });
  it('transport and utilities have their own entries, with an icon (#151)', () => {
    const transit = board.squares.filter((sq) => sq.type === 'transit').map((sq) => sq.id);
    const utility = board.squares.filter((sq) => sq.type === 'utility').map((sq) => sq.id);
    const st = state(board, { [transit[1]]: { owner: 'me', mortgaged: true }, [utility[0]]: { owner: 'me' }, [utility[1]]: { owner: 'me' } });
    const [tr, ut] = kindTally(board, st, 'me');
    expect([tr.kind, tr.have, tr.total, tr.complete, tr.mortgaged]).toEqual(['transit', 1, transit.length, false, 1]);
    expect(tr.icon).toBe(board.squares.find((sq) => sq.id === transit[1])!.icon);
    expect([ut.kind, ut.have, ut.total, ut.complete]).toEqual(['utility', 2, 2, true]);
    expect(groupTally(board, st, 'me')).toEqual([]);
    expect(kindTally(board, state(board, {}), 'me')).toEqual([]);
  });
});
