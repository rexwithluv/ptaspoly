import { describe, expect, it } from 'vitest';
import { loadBoards, loadJails } from './testing/boards';
import { toneOf } from './tone';

const boards = loadBoards();
const jails = loadJails().jails;
const jail = (id: string | null) => (id ? { id, tone: jails[id].tone } : { id: null });

describe('who a game is for', () => {
  // the same table as backend/tests/api/test_tone.py
  it.each([
    ['default', null, false, 'spicy', 'jail'], ['default', 'grandma', false, 'all', null], ['default', 'classic', false, 'all', null],
    ['default', null, true, 'spicy', 'streetlights'], ['default', 'grandma', true, 'spicy', 'streetlights'],
    ['usc', null, false, 'all', null], ['usc', 'grandma', false, 'all', null], ['usc', null, true, 'spicy', 'streetlights'],
    ['boyberry', null, false, 'adult', null], ['boyberry', null, true, 'adult', null]
  ] as const)('%s, jail %s, streetlights %s: %s', (board, j, lamps, tone, why) => {
    expect(toneOf(boards[board], jail(j), lamps)).toEqual({ tone, why });
  });

  it('says nothing about a board without a tone', () => {
    expect(toneOf({}, undefined, true)).toEqual({ tone: null, why: null });
  });
});
