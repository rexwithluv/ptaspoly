import { describe, expect, it } from 'vitest';
import { bidCheck, quickBids, sortAuctions, squareHints, stepBid } from './auction';
import { loadBoards } from './testing/boards';
import type { GameState } from './types';

const board = loadBoards().default;
const state = (owners: Record<string, string>): GameState =>
  ({ properties: Object.fromEntries(board.squares.filter((s) => s.price).map((s) => [s.id, { owner: owners[s.id] ?? null, level: 0, mortgaged: false }])) }) as unknown as GameState;
const group = (id: string) => board.squares.find((s) => s.id === id)!.group!;
const sameGroup = (id: string) => board.squares.filter((s) => s.group === group(id) && s.id !== id).map((s) => s.id);

describe('square hints (#auctions)', () => {
  const street = board.squares.find((s) => s.type === 'street' && board.squares.filter((x) => x.group === s.group).length === 3)!;
  it('this street completes your group', () => {
    const st = state(Object.fromEntries(sameGroup(street.id).map((id) => [id, 'me'])));
    expect(squareHints(board, st, 'me', street.id)[0]).toEqual({ kind: 'you_complete', group: street.group });
  });
  it('it would complete someone else\'s group', () => {
    const st = state(Object.fromEntries(sameGroup(street.id).map((id) => [id, 'bea'])));
    expect(squareHints(board, st, 'me', street.id)[0]).toEqual({ kind: 'other_completes', group: street.group, who: 'bea' });
  });
  it('nothing about the group when it is split or free', () => {
    const [a, b] = sameGroup(street.id);
    expect(squareHints(board, state({ [a]: 'me', [b]: 'bea' }), 'me', street.id).map((h) => h.kind)).toEqual(['rent']);
    expect(squareHints(board, state({}), 'me', street.id).map((h) => h.kind)).toEqual(['rent']);
  });
  it('rent alone and with the whole group (it doubles)', () => {
    expect(squareHints(board, state({}), 'me', street.id).at(-1)).toEqual({ kind: 'rent', base: street.rents![0], group: street.rents![0] * 2 });
  });
  it('transport and services count what you already own', () => {
    const transits = board.squares.filter((s) => s.type === 'transit');
    const st = state({ [transits[0].id]: 'me', [transits[1].id]: 'me' });
    expect(squareHints(board, st, 'me', transits[2].id)).toEqual([{ kind: 'transit', n: 3, rent: transits[2].rents![2] }]);
    const utilities = board.squares.filter((s) => s.type === 'utility');
    expect(squareHints(board, state({ [utilities[0].id]: 'me' }), 'me', utilities[1].id)).toEqual([{ kind: 'utility', n: 2, mult: utilities[1].multipliers![1] }]);
  });
});

describe('bid card', () => {
  it('quick bids: half, price, a bit above and everything, only what you can pay', () => {
    expect(quickBids(290, 1240, 10)).toEqual([
      { amount: 145, what: 'half' }, { amount: 290, what: 'price' }, { amount: 350, what: 'above' }, { amount: 1240, what: 'all' }
    ]);
    expect(quickBids(270, 60, 10)).toEqual([{ amount: 60, what: 'all' }]);
    expect(quickBids(270, 5, 10)).toEqual([]);
    expect(quickBids(290, 290, 10).map((q) => q.what)).toEqual(['half', 'price']); // "all" would repeat the price
  });
  it('checks what was typed', () => {
    expect(bidCheck('', 10, 100).problem).toBe('empty');
    expect(bidCheck('5', 10, 100).problem).toBe('too_low');
    expect(bidCheck('1.500', 10, 1240)).toEqual({ value: 1500, problem: 'too_high' });
    expect(bidCheck('175 ptas', 10, 1240)).toEqual({ value: 175, problem: null });
  });
  it('steps stay between the minimum and your cash', () => {
    expect(stepBid(175, 10, 10, 1240)).toBe(185);
    expect(stepBid(5, -10, 10, 1240)).toBe(10);
    expect(stepBid(1235, 10, 10, 1240)).toBe(1240);
    expect(stepBid(NaN, 10, 10, 1240)).toBe(10);
  });
});

describe('several auctions at once (#311)', () => {
  const squares = ['go', 's1', 's2', 's3', 's4'].map((id) => ({ id }));
  const a = (square: string, my_bid: { amount: number | null } | null = null) => ({ square, my_bid });
  const order = (list: ReturnType<typeof a>[]) => sortAuctions(list, squares).map((x) => x.square);

  it('go in the order of the board, not of arrival', () => {
    expect(order([a('s4'), a('s1'), a('s3')])).toEqual(['s1', 's3', 's4']);
  });

  it('the ones waiting for your answer first; passing is an answer', () => {
    expect(order([a('s2', { amount: null }), a('s4'), a('s1', { amount: 90 }), a('s3')])).toEqual(['s3', 's4', 's1', 's2']);
  });
});
