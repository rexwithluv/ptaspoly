import { beforeEach, describe, expect, it } from 'vitest';
import { memory, outcomeOf, tipFor, TIPS, type Tip } from './practice';
import { es } from './i18n/es';
import { gl } from './i18n/gl';
import type { Board, Game, GameEvent } from './types';

const board = {
  groups: [{ id: 'a' }, { id: 'b' }],
  squares: [
    { id: 'a1', type: 'street', group: 'a' }, { id: 'a2', type: 'street', group: 'a' },
    { id: 'b1', type: 'street', group: 'b' }, { id: 'b2', type: 'street', group: 'b' }
  ]
} as unknown as Board;

type Over = Partial<Game> & { phase?: string; round?: number; cash?: number; owners?: Record<string, string>; levels?: Record<string, number> };
function game({ phase = 'awaiting_roll', round = 1, cash = 1500, owners = {}, levels = {}, ...over }: Over = {}): Game {
  return {
    status: 'active', my_turn: true, allowed_actions: ['roll'], square_actions: {}, auctions: [], winner_participant_id: null,
    trades_pending: { incoming: 0, outgoing: 0 },
    participants: [{ id: 1, engine_id: 'p1', is_me: true }, { id: 2, engine_id: 'p2' }, { id: 3, engine_id: 'p3' }],
    state: {
      phase, round, players: [{ id: 'p1', cash }, { id: 'p2', cash: 1500 }],
      properties: Object.fromEntries(['a1', 'a2', 'b1', 'b2'].map((s) => [s, { owner: owners[s] ?? null, level: levels[s] ?? 0, mortgaged: false }]))
    },
    ...over
  } as unknown as Game;
}
const ev = (kind: string, player: string | null, data = {}) => ({ seq: 1, kind, player, data }) as unknown as GameEvent;
const tip = (g: Game, seen: Tip[] = [], events: GameEvent[] = []) => tipFor(g, board, events, new Set(seen));

describe('the advice of the practice game', () => {
  it('tells each thing when it happens', () => {
    expect(tip(game())).toBe('roll');
    expect(tip(game({ phase: 'awaiting_buy', allowed_actions: ['buy', 'decline'] }))).toBe('buy');
    expect(tip(game({ phase: 'in_jail' }))).toBe('jail');
    expect(tip(game({ phase: 'raising_funds', allowed_actions: ['auto_liquidate'] }))).toBe('debt');
    expect(tip(game({ allowed_actions: ['end_turn'] }))).toBe('end');
    expect(tip(game({ auctions: [{ my_bid: null }] as never }))).toBe('auction');
    expect(tip(game({ auctions: [{ my_bid: { amount: null } }] as never }))).toBe('roll');
    expect(tip(game({ trades_pending: { incoming: 1, outgoing: 0 } }))).toBe('trade');
    expect(tip(game({ owners: { a1: 'p1', a2: 'p1' } }))).toBe('group');
    expect(tip(game({ owners: { a1: 'p1', a2: 'p1' }, levels: { a1: 1 } }), ['group'])).toBe('build');
    expect(tip(game(), [], [ev('paid', 'p1', { reason: 'rent' })])).toBe('rent');
    expect(tip(game(), [], [ev('paid', 'p2', { reason: 'rent' }), ev('paid', 'p1', { reason: 'tax' })])).toBe('roll');
    expect(tip(game({ cash: 90, square_actions: { a1: ['mortgage'] } }))).toBe('mortgage');
    expect(tip(game({ round: 3, owners: { a1: 'p1', a2: 'p2' } }), ['roll'])).toBe('deal');
    expect(tip(game({ round: 2, owners: { a1: 'p1', a2: 'p2' } }), ['roll'])).toBe(null);
  });
  it('tells it once, and nothing when it is over or it is not your turn', () => {
    expect(tip(game(), ['roll'])).toBe(null);
    expect(tip(game({ my_turn: false }))).toBe(null);
    expect(tip(game({ status: 'finished' }))).toBe(null);
    expect(tip(game({ allowed_actions: ['roll', 'end_turn'] }), Object.keys(TIPS) as Tip[])).toBe(null);
  });
  it('has its words in both languages', () => {
    for (const words of [es, gl] as Record<string, unknown>[])
      for (const k of Object.keys(TIPS)) {
        expect(words[`tip.${k}`], k).toBeTruthy();
        expect(words[`tip.${k}_text`], k).toBeTruthy();
      }
  });
});

describe('how it went', () => {
  const end = [ev('game_finished', null, { net_worth: { p1: 2140, p2: 3000, p3: 900 } })];
  it('gives your place and your worth', () => {
    expect(outcomeOf(game({ winner_participant_id: 2 }), end)).toEqual({ place: 2, worth: 2140 });
    expect(outcomeOf(game({ winner_participant_id: 1 }), end)).toEqual({ place: 1, worth: 2140 });
    expect(outcomeOf(game({ winner_participant_id: 2 }), [ev('game_finished', null, { net_worth: { p2: 1 } })])).toEqual({ place: null, worth: 0 });
  });
});

describe('what the browser remembers', () => {
  const kept: Record<string, string> = {};
  beforeEach(() => {
    for (const k of Object.keys(kept)) delete kept[k];
    globalThis.localStorage = { getItem: (k: string) => kept[k] ?? null, setItem: (k: string, v: string) => { kept[k] = v; } } as Storage;
  });
  it('is only about the game under way', () => {
    memory.write('one', true, new Set<Tip>(['roll']));
    expect(memory.read('one')).toEqual({ off: true, seen: ['roll'] });
    expect(memory.read('two')).toEqual({ off: false, seen: [] });
    kept['ptaspoly.practice'] = '{broken';
    expect(memory.read('one')).toEqual({ off: false, seen: [] });
  });
});
