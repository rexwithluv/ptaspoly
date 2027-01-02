import { describe, expect, it } from 'vitest';
import { BOARD_MUSIC, momentOf, situationOf, songsFor, trackFor, type Situation } from './soundtrack';
import { STYLES } from './music-engine';
import type { Game, GameState, PlayerState } from './types';

const calm: Situation = { finished: false, auction: false, praying: false, jailed: false, night: null };
const player = (id: string, extra: Partial<PlayerState> = {}): PlayerState => ({
  id, position: 0, cash: 1500, in_jail: false, jail_attempts: 0, jail_cards: [], bankrupt: false, ...extra
});
function game(extra: Partial<GameState> = {}, rest: Partial<Pick<Game, 'status' | 'auctions'>> = {}) {
  const state = {
    rules: { starting_cash: 1500, salary: 200, jail_fine: 50, max_jail_attempts: 3, max_rounds: null, unmortgage_interest_pct: 10 },
    players: [player('p1'), player('p2')], current: 0, phase: 'awaiting_roll', properties: {}, turn_number: 1, round: 1,
    extra_roll: false, last_roll: null, pending_buy: null, winner: null, ...extra
  } as GameState;
  return { status: 'active' as Game['status'], auctions: [] as Game['auctions'], state, ...rest };
}
const debt = { amount: 300, creditor: null, reason: 'tax', square: null };

describe('the board piece', () => {
  it('Tui-Vigo (the default board) plays «Ascensor», the USC its own', () => {
    expect(trackFor('default', calm)).toBe('tui');
    expect(trackFor('usc', calm)).toBe('usc');
  });

  it('any other board, or none known, sounds like Tui-Vigo', () => {
    expect(trackFor('sen-lista', calm)).toBe('tui');
    expect(trackFor(undefined, calm)).toBe('tui');
    expect(trackFor('', calm)).toBe('tui');
  });

  it('no game on screen, no music', () => {
    expect(trackFor('default', null)).toBeNull();
  });

  it('every piece in the map exists', () => {
    for (const { track, moments } of Object.values(BOARD_MUSIC)) {
      expect(STYLES[track]).toBeDefined();
      for (const t of Object.values(moments ?? {})) expect(STYLES[t!]).toBeDefined();
    }
  });
});

describe('the pieces sound as the approved demo', () => {
  it('tempos, voices and the wall filter', () => {
    expect(STYLES.tui).toMatchObject({ bpm: 100, keys: 'ep', drums: 2, cut: 20000 });
    expect(STYLES.usc).toMatchObject({ bpm: 108, keys: 'vib' });
    expect(STYLES.usc.ch[0][0]).toBe(STYLES.tui.ch[0][0] - 2); // a tone lower
    expect(STYLES.jail).toMatchObject({ bpm: 80, drums: 0, mel: null, cut: 700 });
    expect(STYLES.night).toMatchObject({ bpm: 88, lead: 'sax' });
    expect(STYLES.pray).toMatchObject({ bpm: 60, keys: 'organ', drums: -1 });
    expect(STYLES.pray.ch).toEqual(STYLES.tui.ch); // the same chords
    expect(STYLES.auction).toMatchObject({ bpm: 124, tick: true });
    expect(STYLES.end).toMatchObject({ bright: true });
    expect(STYLES.end.ch[0][0]).toBe(STYLES.tui.ch[0][0] + 2); // a tone higher
  });
});

describe('moments and their priority', () => {
  it('each moment on its own', () => {
    expect(trackFor('usc', { ...calm, finished: true })).toBe('end');
    expect(trackFor('usc', { ...calm, auction: true })).toBe('auction');
    expect(trackFor('usc', { ...calm, praying: true })).toBe('pray');
    expect(trackFor('usc', { ...calm, jailed: true })).toBe('jail');
    expect(trackFor('usc', { ...calm, night: 'other' })).toBe('night');
    expect(trackFor('usc', { ...calm, night: 'mine' })).toBe('night');
  });

  it('end > auction > praying > your night > jail > someone else\'s night', () => {
    const all: Situation = { finished: true, auction: true, praying: true, jailed: true, night: 'mine' };
    expect(momentOf(all)).toBe('end');
    expect(momentOf({ ...all, finished: false })).toBe('auction');
    expect(momentOf({ ...all, finished: false, auction: false })).toBe('pray');
    expect(momentOf({ ...calm, jailed: true, night: 'mine' })).toBe('my_night');
    expect(momentOf({ ...calm, jailed: true, night: 'other' })).toBe('jail');
    expect(momentOf({ ...calm, night: 'other' })).toBe('night');
    expect(momentOf(calm)).toBeNull();
  });

  it('the BoyBerry sounds like itself in every moment, and the others as always', () => {
    const own = { finished: 'bb_end', auction: 'bb_auction', praying: 'bb_pray', jailed: 'bb_jail' };
    for (const [k, track] of Object.entries(own)) expect(trackFor('boyberry', { ...calm, [k]: true })).toBe(track);
    for (const night of ['mine', 'other'] as const) expect(trackFor('boyberry', { ...calm, night })).toBe('bb_night');
    expect(trackFor('boyberry', calm)).toBe('boyberry');
    expect(['bb_jail', 'bb_night', 'bb_pray', 'bb_auction', 'bb_end'].every((id) => STYLES[id as keyof typeof STYLES].groove)).toBe(true);
  });

  it('in Cruising a phone has something to play: not only the kick and the bass, nor all of it cut off', () => {
    const { cut, groove } = STYLES.bb_jail;
    expect(cut).toBeGreaterThanOrEqual(700); // a phone plays next to nothing under 400 Hz
    expect(groove?.lead.some((bar) => bar.length)).toBe(true);
    expect(groove?.stab).toContain('x');
  });

  it('a board can bring its own piece for a moment', () => {
    BOARD_MUSIC.test_board = { track: 'usc', moments: { jail: 'pray' } };
    try {
      expect(trackFor('test_board', { ...calm, jailed: true })).toBe('pray');
      expect(trackFor('test_board', { ...calm, auction: true })).toBe('auction');
      expect(trackFor('test_board', calm)).toBe('usc');
    } finally {
      delete BOARD_MUSIC.test_board;
    }
  });
});

describe('the situation, read from the game', () => {
  it('a quiet turn', () => {
    expect(situationOf(game(), 'p1')).toEqual(calm);
  });

  it('the lobby, or no game: no situation', () => {
    expect(situationOf(game({}, { status: 'lobby' }), 'p1')).toBeNull();
    expect(situationOf(null, 'p1')).toBeNull();
  });

  it('the end screen', () => {
    expect(situationOf(game({ phase: 'finished' }, { status: 'finished' }), 'p1')?.finished).toBe(true);
  });

  it('an open auction, only until you bid or pass; someone only looking keeps the board\'s music', () => {
    const open = (my_bid: { amount: number | null } | null, key = 'a1') => ({ key, square: 's1', status: 'open', min_bid: 10, ends_at: '', opened_by: null, total: 2, responded: [], my_bid });
    const heard = (list: ReturnType<typeof open>[], who: string | null = 'p2') => situationOf(game({}, { auctions: list }), who)?.auction;
    expect(heard([open(null)])).toBe(true);
    expect(heard([open({ amount: 50 })])).toBe(false);
    expect(heard([open({ amount: null })])).toBe(false); // passing is an answer too
    expect(heard([open({ amount: 50 }), open(null, 'a2')])).toBe(true); // one still to answer
    expect(heard([open(null)], null)).toBe(false);
    const broke = game({ players: [player('p1'), player('p2', { bankrupt: true })] }, { auctions: [open(null)] });
    expect(situationOf(broke, 'p2')?.auction).toBe(false);
  });

  it('jail is yours only, and not once you are broke', () => {
    const g = game({ players: [player('p1', { in_jail: true }), player('p2')] });
    expect(situationOf(g, 'p1')?.jailed).toBe(true);
    expect(situationOf(g, 'p2')?.jailed).toBe(false);
    expect(situationOf(game({ players: [player('p1', { in_jail: true, bankrupt: true })] }), 'p1')?.jailed).toBe(false);
  });

  it('praying: confessing or waiting for the answer, not once it went unanswered', () => {
    const prayer = (status: 'offered' | 'praying' | 'unanswered') => game({ prayer: { player: 'p1', debt, questions: [], answers: [], status, until: null } });
    expect(situationOf(prayer('offered'), 'p1')?.praying).toBe(true);
    expect(situationOf(prayer('praying'), 'p1')?.praying).toBe(true);
    expect(situationOf(prayer('unanswered'), 'p1')?.praying).toBe(false);
    expect(situationOf(prayer('praying'), 'p2')?.praying).toBe(false);
  });

  it('«Noche de farolas»: yours when it is your turn, someone else\'s otherwise', () => {
    const g = game({ phase: 'streetlights', current: 1 });
    expect(situationOf(g, 'p2')?.night).toBe('mine');
    expect(situationOf(g, 'p1')?.night).toBe('other');
    expect(situationOf(g, null)?.night).toBe('other');
  });
});

describe('the tracks uploaded for the board', () => {
  const tracks = [{ id: 1, moment: 'game' }, { id: 2, moment: 'game' }, { id: 3, moment: 'auction' }, { id: 4, moment: 'night' }, { id: 5, moment: 'end' }, { id: 6, moment: 'pray' }] as const;
  const heard = (s: Situation | null) => songsFor([...tracks], s);

  it('each moment has its own, and a night is the same whoever is out', () => {
    expect(heard(calm)).toEqual([1, 2]);
    expect(heard({ ...calm, auction: true })).toEqual([3]);
    expect(heard({ ...calm, night: 'mine' })).toEqual([4]);
    expect(heard({ ...calm, night: 'other' })).toEqual([4]);
    expect(heard({ ...calm, praying: true })).toEqual([6]);
    expect(heard({ ...calm, finished: true, auction: true })).toEqual([5]);
  });

  it('a moment without any, or no game: none, never those of the game', () => {
    expect(heard({ ...calm, jailed: true })).toEqual([]);
    expect(heard(null)).toEqual([]);
  });
});
