import { describe, expect, it } from 'vitest';
import { i18n, loc } from './i18n/index.svelte';
import { CHIP_RE } from './squares';
import { changeText, groupedSquares, isSame, listed, sideChange, sideText, tradeable, tradeHints } from './trade';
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

describe('a counter-offer says what it changes', () => {
  const cards = (s: TradeSide, n: number): TradeSide => ({ ...s, jail_cards: n });
  const say = (ask: [TradeSide, TradeSide], give: [TradeSide, TradeSide]) =>
    changeText(board, sideChange(...ask), sideChange(...give)).replace(CHIP_RE, (_, id: string) => loc(board.squares.find((s) => s.id === id)!.name));
  const nothing: [TradeSide, TradeSide] = [side(), side()];

  it('nothing, whatever the order of the squares', () => {
    expect(isSame(sideChange(side(['s01', 's02'], 50), side(['s02', 's01'], 50)))).toBe(true);
    expect(isSame(sideChange(side(['s01'], 50), side(['s01'], 40)))).toBe(false);
    expect(isSame(sideChange(side(), cards(side(), 1)))).toBe(false);
  });
  it('the sentence, in both languages', () => {
    i18n.locale = 'es';
    expect(say([side(['s05'], 200), side(['s05', 's04'], 100)], [side(['s16']), side(['s09'])]))
      .toBe('Pides también Rúa Tide y 100 ptas menos. Das Praia da Ladeira en vez de Porta do Sol.');
    expect(say([side(['s05', 's04']), cards(side(['s05'], 1500), 1)], nothing))
      .toBe('Ya no pides Rúa Tide. Pides 1.500 ptas más y 1 carta de Cruising más.');
    expect(say(nothing, [side(['s16']), side(['s09'], 30)])).toBe('Das Praia da Ladeira en vez de Porta do Sol, y 30 ptas más.');
    expect(say(nothing, [side([], 30), side(['s04', 's05', 's09'], 30)])).toBe('Das también Rúa Tide, Praza do Concello y Praia da Ladeira.');
    i18n.locale = 'gl';
    expect(say([side([], 200), side(['s04'], 100)], [side(['s16']), side()])).toBe('Pides tamén Rúa Tide e 100 ptas menos. Xa non dás Porta do Sol.');
    i18n.locale = 'es';
  });
  it('«y» turns into «e» before a name that sounds like i', () => {
    i18n.locale = 'es';
    expect(listed(['Bouzas', 'Illas Cíes'])).toBe('Bouzas e Illas Cíes');
    expect(listed(['Bouzas', 'Hierro'])).toBe('Bouzas y Hierro');
    expect(listed(['Teis'])).toBe('Teis');
  });
  it('one side of a trade in words', () => {
    i18n.locale = 'es';
    expect(sideText(board, side())).toBe('');
    expect(sideText(board, cards(side(['s04'], 200), 2)).replace(CHIP_RE, '$1')).toBe('s04, 200 ptas y 2 cartas de Cruising');
  });
});
