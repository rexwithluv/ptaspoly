import { describe, expect, it } from 'vitest';
import { groupedSquares, tradeable, tradeHints } from './trade';
import { loadBoards } from './testing/boards';
import type { GameState, TradeSide } from './types';

const board = loadBoards().default;
const state = (props: Record<string, { owner: string; level?: number }>): GameState =>
  ({
    properties: Object.fromEntries(
      board.squares.filter((s) => s.price).map((s) => [s.id, { owner: props[s.id]?.owner ?? null, level: props[s.id]?.level ?? 0, mortgaged: false }])
    )
  }) as unknown as GameState;
const side = (squares: string[] = [], cash = 0): TradeSide => ({ squares, cash, jail_cards: 0 });
const streets = (g: string) => board.squares.filter((s) => s.type === 'street' && s.group === g).map((s) => s.id);
const [g2a, g2b, g2c] = streets('g2');

describe('tradeable (#183)', () => {
  it('your properties, but not a group with buildings', () => {
    const st = state({ [g2a]: { owner: 'me', level: 1 }, [g2b]: { owner: 'me' }, s09: { owner: 'me' }, t01: { owner: 'me' }, s10: { owner: 'bea' } });
    expect(tradeable(board, st, 'me').map((s) => s.id)).toEqual(['t01', 's09']);
  });
});

describe('groupedSquares (#183)', () => {
  it('colour groups in board order, then transport and services', () => {
    const pick = board.squares.filter((s) => ['u01', 's09', 't01', g2b, g2a].includes(s.id));
    const out = groupedSquares(board, pick);
    expect(out.map((g) => g.key)).toEqual(['g2', 'g4', 'transit', 'utility']);
    expect(out[0].squares.map((s) => s.id)).toEqual([g2a, g2b]);
  });
});

describe('tradeHints (#183)', () => {
  it('the street you get completes your group', () => {
    const st = state({ [g2a]: { owner: 'me' }, [g2b]: { owner: 'me' }, [g2c]: { owner: 'bea' } });
    expect(tradeHints(board, st, 'me', 'bea', side([], 100), side([g2c]))).toEqual([{ kind: 'you_complete', group: board.groups[1] }]);
  });
  it('the street you give completes theirs', () => {
    const st = state({ [g2a]: { owner: 'bea' }, [g2b]: { owner: 'bea' }, [g2c]: { owner: 'me' } });
    expect(tradeHints(board, st, 'me', 'bea', side([g2c]), side()).map((h) => h.kind)).toEqual(['they_complete']);
  });
  it('giving away a street of a whole group breaks it', () => {
    const st = state({ [g2a]: { owner: 'me' }, [g2b]: { owner: 'me' }, [g2c]: { owner: 'me' } });
    expect(tradeHints(board, st, 'me', 'bea', side([g2a]), side()).map((h) => h.kind)).toEqual(['you_break']);
  });
  it('nothing for money only, or for a group still split', () => {
    const st = state({ [g2a]: { owner: 'me' }, [g2c]: { owner: 'bea' } });
    expect(tradeHints(board, st, 'me', 'bea', side([], 50), side())).toEqual([]);
    expect(tradeHints(board, st, 'me', 'bea', side(), side([g2c]))).toEqual([]);
  });
});
