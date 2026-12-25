import { describe, expect, it } from 'vitest';
import { cardText, emptyState, mortgageOf, otherSquares, sortedCards, streetsByGroup, summary } from './boards';
import type { Board } from './types';

const board: Board = {
  id: 'mini',
  name: { es: 'Mini', gl: 'Mini' },
  groups: [
    { id: 'g1', color: '#aaa', build_cost: 50, name: { es: 'Uno', gl: 'Un' } },
    { id: 'g2', color: '#bbb', build_cost: 100, name: { es: 'Dos', gl: 'Dous' } },
    { id: 'g3', color: '#ccc', build_cost: 150, name: { es: 'Vacío', gl: 'Baleiro' } }
  ],
  squares: [
    { id: 'go', type: 'go', name: { es: 'Salida' } },
    { id: 's1', type: 'street', group: 'g1', price: 60, rents: [2, 10, 30, 90, 160, 250], name: { es: 'Rúa 1' } },
    { id: 'tx', type: 'tax', amount: 200, name: { es: 'IBI' } },
    { id: 't1', type: 'transit', price: 200, rents: [25, 50, 100, 200], name: { es: 'Tren' } },
    { id: 's2', type: 'street', group: 'g2', price: 411, rents: [1, 2, 3, 4, 5, 6], name: { es: 'Rúa 2' } },
    { id: 'u1', type: 'utility', price: 150, multipliers: [4, 10], name: { es: 'Luz' } },
    { id: 's3', type: 'street', group: 'g1', price: 80, rents: [1, 2, 3, 4, 5, 6], name: { es: 'Rúa 3' } }
  ],
  decks: {}
};

describe('the «Boards» page', () => {
  it('draws the board with nobody on it and everything free', () => {
    const s = emptyState(board);
    expect(s.players).toEqual([]);
    expect(Object.keys(s.properties).sort()).toEqual(['s1', 's2', 's3', 't1', 'u1']);
    expect(Object.values(s.properties).every((p) => p.owner === null && p.level === 0 && !p.mortgaged)).toBe(true);
  });

  it('sums the board up', () => {
    expect(summary(board)).toEqual({ squares: 7, streets: 3, groups: 3, transits: 1, utilities: 1, taxes: 1, priceMin: 60, priceMax: 411 });
  });

  it('lists the streets by colour group, in board order, and skips empty groups', () => {
    const groups = streetsByGroup(board);
    expect(groups.map((g) => g.group.id)).toEqual(['g1', 'g2']);
    expect(groups[0].streets.map((s) => s.id)).toEqual(['s1', 's3']);
    expect(otherSquares(board).map((s) => s.id)).toEqual(['tx', 't1', 'u1']);
  });

  it('gives half the price as the mortgage, rounded down like the engine', () => {
    expect(mortgageOf(board.squares[4])).toBe(205);
  });

  it('shows the cards in alphabetical order in the reader’s language', () => {
    const cards = [
      { id: 'c', text: { es: 'Zapatos', gl: 'Avoa' }, effect: { type: 'pay' } },
      { id: 'a', text: { es: 'Árbol', gl: 'Zoca' }, effect: { type: 'pay' } },
      { id: 'b', text: { es: 'Bici', gl: 'Bici' }, effect: { type: 'pay' } }
    ];
    expect(sortedCards(cards, (t) => t.es, 'es').map((c) => c.id)).toEqual(['a', 'b', 'c']);
    expect(sortedCards(cards, (t) => t.gl, 'gl').map((c) => c.id)).toEqual(['c', 'b', 'a']);
  });
});

describe('las dos frases de una carta', () => {
  const text = { es: 'uno', gl: 'un' }, alt = { es: 'dos', gl: 'dous' };
  it('elige por el número de la jugada, y sin segunda frase siempre la misma', () => {
    const card = { id: 'x', text, alt, effect: { type: 'move' } };
    expect([cardText(card, 4), cardText(card, 5), cardText(card)]).toEqual([text, alt, text]);
    expect(cardText({ ...card, alt: undefined }, 5)).toBe(text);
    expect(cardText(undefined, 5)).toBeUndefined();
  });
});
