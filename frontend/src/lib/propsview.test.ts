import { describe, expect, it } from 'vitest';
import { propGroups, rentNow } from './propsview';
import { loadBoards } from './testing/boards';
import type { Board, GameState, Square } from './types';

const board: Board = loadBoards().default;
type P = { owner?: string; level?: number; mortgaged?: boolean };
const state = (props: Record<string, P>): GameState =>
  ({
    properties: Object.fromEntries(
      board.squares.filter((s) => s.price).map((s) => [s.id, { owner: props[s.id]?.owner ?? null, level: props[s.id]?.level ?? 0, mortgaged: !!props[s.id]?.mortgaged }])
    )
  }) as unknown as GameState;
const streets = (g: number) => board.squares.filter((s) => s.type === 'street' && s.group === board.groups[g].id);
const kind = (k: Square['type']) => board.squares.filter((s) => s.type === k);

describe('rentNow (#184): the same rents as the engine', () => {
  const [a, ...rest] = streets(1);
  it('a street: base, double with the whole group, by level, nothing if mortgaged or free', () => {
    expect(rentNow(board, state({ [a.id]: { owner: 'me' } }), a)).toEqual({ amount: a.rents![0] });
    const all = Object.fromEntries([a, ...rest].map((s) => [s.id, { owner: 'me' }]));
    expect(rentNow(board, state(all), a)).toEqual({ amount: a.rents![0] * 2 });
    expect(rentNow(board, state({ ...all, [a.id]: { owner: 'me', level: 3 } }), a)).toEqual({ amount: a.rents![3] });
    expect(rentNow(board, state({ ...all, [a.id]: { owner: 'me', mortgaged: true } }), a)).toBeNull();
    expect(rentNow(board, state({}), a)).toBeNull();
  });
  it('the group doubles the rent even with another of its streets mortgaged', () => {
    const all = Object.fromEntries([a, ...rest].map((s) => [s.id, { owner: 'me', mortgaged: s !== a }]));
    expect(rentNow(board, state(all), a)).toEqual({ amount: a.rents![0] * 2 });
  });
  it('transport by how many you own, services by the dice', () => {
    const [t1, t2] = kind('transit');
    const [u1, u2] = kind('utility');
    expect(rentNow(board, state({ [t1.id]: { owner: 'me' }, [t2.id]: { owner: 'me' } }), t1)).toEqual({ amount: t1.rents![1] });
    expect(rentNow(board, state({ [t1.id]: { owner: 'me' }, [t2.id]: { owner: 'bea' } }), t1)).toEqual({ amount: t1.rents![0] });
    expect(rentNow(board, state({ [u1.id]: { owner: 'me' }, [u2.id]: { owner: 'me' } }), u1)).toEqual({ times: u1.multipliers![1] });
  });
});

describe('propGroups (#184)', () => {
  const [a, b, c] = streets(1);
  it('nothing without properties, or for nobody', () => {
    expect(propGroups(board, state({}), 'me')).toEqual([]);
    expect(propGroups(board, state({ [a.id]: { owner: 'me' } }), null)).toEqual([]);
  });
  it('what you have, what you lack and who has it', () => {
    const [g] = propGroups(board, state({ [a.id]: { owner: 'me', mortgaged: true }, [b.id]: { owner: 'bea' } }), 'me');
    expect([g.kind, g.have, g.complete, g.mortgaged]).toEqual(['street', 1, false, 1]);
    expect(g.items.map((i) => [i.mine, i.other, i.tradeable])).toEqual([[true, null, false], [false, 'bea', true], [false, null, false]]);
  });
  it('a complete group; transport and services come last', () => {
    const st = state({ [a.id]: { owner: 'me' }, [b.id]: { owner: 'me' }, [c.id]: { owner: 'me' }, [kind('utility')[0].id]: { owner: 'me' }, [kind('transit')[0].id]: { owner: 'me' } });
    const groups = propGroups(board, st, 'me');
    expect(groups.map((g) => g.kind)).toEqual(['street', 'transit', 'utility']);
    expect(groups[0].complete).toBe(true);
  });
});
