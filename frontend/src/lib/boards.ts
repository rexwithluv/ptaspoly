/*
 * The «Boards» page: a board before playing. Its squares, values and cards, from the same board
 * data a game uses, and an empty game state so the game's own board and title deeds can draw it.
 */
import type { Board, Card, GameState, Group, Localized, Square } from './types';

/** A game state with nobody playing and every property free: what the board looks like before a game. */
export function emptyState(board: Board): GameState {
  return {
    rules: { starting_cash: 1500, salary: 200, jail_fine: 50, max_jail_attempts: 3, max_rounds: null, unmortgage_interest_pct: 10 },
    players: [],
    current: 0,
    phase: 'awaiting_roll',
    properties: Object.fromEntries(
      board.squares.filter((s) => s.price).map((s) => [s.id, { owner: null, level: 0, mortgaged: false }])
    ),
    turn_number: 0,
    round: 1,
    extra_roll: false,
    last_roll: null,
    pending_buy: null,
    winner: null
  };
}

export type BoardSummary = {
  squares: number; streets: number; groups: number; transits: number; utilities: number; taxes: number;
  priceMin: number; priceMax: number;
};

export function summary(board: Board): BoardSummary {
  const count = (type: Square['type']) => board.squares.filter((s) => s.type === type).length;
  const prices = board.squares.map((s) => s.price ?? 0).filter((p) => p > 0);
  return {
    squares: board.squares.length,
    streets: count('street'),
    groups: board.groups.length,
    transits: count('transit'),
    utilities: count('utility'),
    taxes: count('tax'),
    priceMin: prices.length ? Math.min(...prices) : 0,
    priceMax: prices.length ? Math.max(...prices) : 0
  };
}

/** The streets of each colour group, in board order. */
export function streetsByGroup(board: Board): { group: Group; streets: Square[] }[] {
  return board.groups
    .map((group) => ({ group, streets: board.squares.filter((s) => s.type === 'street' && s.group === group.id) }))
    .filter((g) => g.streets.length > 0);
}

/** Transport, services and taxes, in board order. */
export function otherSquares(board: Board): Square[] {
  return board.squares.filter((s) => s.type === 'transit' || s.type === 'utility' || s.type === 'tax');
}

/** A deck's cards in alphabetical order in the reader's language: never in the order of a deck. */
export function sortedCards(cards: Card[], text: (t: Localized) => string, locale: string): Card[] {
  return [...cards].sort((a, b) => text(a.text).localeCompare(text(b.text), locale) || a.id.localeCompare(b.id));
}

/**
 * What a drawn card says. Some have a second phrase: the number of the play picks one, so the whole
 * table reads the same, today and in the history. Without a number, the first.
 */
export function cardText(card: Card | undefined, seq = 0): Localized | undefined {
  return card?.alt && seq % 2 ? card.alt : card?.text;
}

/** Half the price, as the engine gives when you mortgage a property. */
export const mortgageOf = (sq: Square) => Math.floor((sq.price ?? 0) / 2);
