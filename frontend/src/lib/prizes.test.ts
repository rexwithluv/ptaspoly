import { describe, expect, it } from 'vitest';
import { boardVoice, t } from './i18n/index.svelte';
import { prizes } from './prizes';
import { boardWithJail, loadBoards } from './testing/boards';
import type { Board, GameNumbers, GameStats } from './types';

const zero: Omit<GameNumbers, 'participant_id'> = {
  turns: 0, rent: 0, rent_paid: 0, top_rent: 0, top_cash: 0, salary: 0, taxes: 0, bought: 0, built: 0, at_once: 0, mortgages: 0,
  auctions: 0, trades: 0, rolls: 0, doubles: 0, jailed: 0, cards: 0, ruined: 0
};
const game = (...players: Partial<GameNumbers>[]): GameStats => ({
  round: 1, finished: true, sums: [], visited: null, earned: null, worth: [],
  players: players.map((p, i) => ({ ...zero, ...p, participant_id: i + 1 }))
});
const boards = loadBoards();
const won = (s: GameStats, most?: number) => prizes(s, boards.default, most).map((z) => `${z.key}:${z.player}`);

describe('prizes of a game', () => {
  it('none in a game where nothing happened', () => {
    expect(won(game({}, {}))).toEqual([]);
    expect(won(game({ jailed: 1, trades: 1, doubles: 2 }, {}))).toEqual([]);
  });

  it('a tie is nobody’s', () => expect(won(game({ rent: 500 }, { rent: 500 }, { rent: 100 }))).toEqual([]));

  it('the one for going to jail looks and sounds like the jail of that game', () => {
    const seen = (b: Board) => [prizes(game({ jailed: 3 }, {}), b)[0].icon, t('prize.jailed', { voice: boardVoice(b) })];
    expect(seen(boards.default)).toEqual(['lamp', 'Clientela fija']);
    expect(seen(boards.boyberry)).toEqual(['lamp', 'Clientela fija']);
    expect(seen(boards.usc)).toEqual(['exam', 'Siempre a revisión']);
    expect(seen(boardWithJail(boards.default, 'grandma'))).toEqual(['pot', 'Como en casa']);
    expect(seen(boardWithJail(boards.usc, 'classic'))).toEqual(['bars', 'Reincidente']);
  });

  it('one for everybody before anybody gets two', () => {
    const s = game({ rent: 900, top_rent: 400, jailed: 5, built: 9 }, { trades: 4 }, { taxes: 400 });
    expect(won(s, 3)).toEqual(['rent:1', 'trades:2', 'taxes:3']);
    expect(won(s, 4)).toEqual(['rent:1', 'trades:2', 'taxes:3', 'top_rent:1']);
  });
});
