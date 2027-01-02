import { describe, expect, it } from 'vitest';
import fixture from './fixtures/events.json';
import { describeEvent } from './events';
import { narrate } from './narrator';
import { es } from './i18n/es';
import { gl } from './i18n/gl';
import { boardVoice, i18n, loc, setBoardVoice, t } from './i18n/index.svelte';
import { boardWithJail, loadBoards, loadJails } from './testing/boards';
import type { GameEvent, Participant } from './types';

/*
 * Every kind of event the engine emits (real examples: backend/scripts/dump_events.py) turns
 * into a finished sentence in every language, as the player, as the one it happened to and as
 * a bystander. backend/tests/test_event_fixture.py keeps the fixture complete.
 */
const boards = loadBoards();
const players = ['p0', 'p1', 'p2', 'p3', 'p4', 'p5'];
const participants = players.map((id, i) => ({ engine_id: id, name: ['Ana', 'Bea', 'Cris', 'Dani', 'Eva', 'Fran'][i] })) as unknown as Participant[];

describe('history sentences', () => {
  for (const locale of ['es', 'gl'] as const) {
    it(`${locale}: every event kind reads well`, () => {
      i18n.locale = locale;
      const bad: string[] = [];
      (fixture as Array<{ kind: string; player: string | null; data: Record<string, unknown>; board: string }>).forEach((raw, seq) => {
        const ev = { seq, kind: raw.kind, player: raw.player, data: raw.data, turn: 1, auto: false, at: '' } as unknown as GameEvent;
        const board = boards[raw.board];
        const other = players.find((p) => p !== raw.player && p !== raw.data.to && p !== raw.data.creditor) ?? null;
        for (const me of [raw.player, (raw.data.to as string) ?? null, other]) {
          const text = describeEvent(ev, board, participants, me);
          if (text === null) continue;
          if (!text.trim() || /undefined|NaN|null|\[object|ev\.|—/.test(text) || text.startsWith('(')) {
            bad.push(`${raw.kind} as ${me}: ${text}`);
          }
        }
      });
      expect(bad).toEqual([]);
    });
  }
});

describe('what the server adds to the history', () => {
  it('a rule turned on by the administration reads well in both languages', () => {
    const ev = { seq: 1, kind: 'rule_changed', player: null, data: { rule: 'autopilot_after_timeout' }, turn: 3, auto: true, at: '' } as unknown as GameEvent;
    for (const locale of ['es', 'gl'] as const) {
      i18n.locale = locale;
      const text = describeEvent(ev, boards.default, participants, 'p0') ?? '';
      expect(text).toMatch(/autom.tico/);
      expect(text).not.toMatch(/ev\.|undefined/);
    }
  });
  it('a game on hold, and who woke it up', () => {
    const say = (kind: string, player: string | null) =>
      describeEvent({ seq: 1, kind, player, data: {}, turn: 3, auto: false, at: '' } as unknown as GameEvent, boards.default, participants, 'p0') ?? '';
    i18n.locale = 'es';
    expect([say('game_paused', null), say('game_resumed', null), say('game_resumed', 'p0')]).toEqual([
      'La administración puso la partida en pausa.', 'La administración reanudó la partida.', 'Volviste, y la partida sigue.']);
    expect(say('game_resumed', 'p1')).toMatch(/ volvió, y la partida sigue\.$/);
    i18n.locale = 'gl';
    expect([say('game_paused', null), say('game_resumed', 'p0')].join()).not.toMatch(/ev\.|undefined/);
  });
});

describe("the board's voice (#109)", () => {
  const events = (fixture as Array<{ kind: string; player: string | null; data: Record<string, unknown> }>).map(
    (raw, seq) => ({ seq, kind: raw.kind, player: raw.player, data: raw.data, turn: 1, auto: false, at: '' }) as unknown as GameEvent
  );
  for (const locale of ['es', 'gl'] as const) {
    it(`${locale}: on the USC board nobody goes to Cruising, takes a taxi or passes the Salida`, () => {
      i18n.locale = locale;
      const bad: string[] = [];
      for (const ev of events) {
        for (const me of [ev.player, null]) {
          for (const text of [describeEvent(ev, boards.usc, participants, me), narrate(ev, boards.usc, participants, me)]) {
            if (text && /Cruising|taxi|Salida|Saída/.test(text)) bad.push(`${ev.kind}: ${text}`);
          }
        }
      }
      expect(bad).toEqual([]);
    });
  }
  // another jail (#294): nothing left of the board's own, in the history, the narrator, the cards and the buttons
  const JAIL_KEYS = Object.keys(es).filter((k) => k.endsWith('@grandma')).map((k) => k.split('@')[0]);
  for (const locale of ['es', 'gl'] as const) for (const on of ['default', 'usc']) for (const id of Object.keys(loadJails().jails)) {
    it(`${locale}: ${on} with the jail ${id} never names the board's own`, () => {
      i18n.locale = locale;
      const board = boardWithJail(boards[on], id), voice = boardVoice(board);
      const texts = [
        ...events.flatMap((ev) => [ev.player, null].flatMap((me) => [describeEvent(ev, board, participants, me), narrate(ev, board, participants, me)])),
        ...JAIL_KEYS.flatMap((k) => [1, 2].map((n) => t(k, { voice, who: 'Ana', n, amount: 50, attempt: 1, pick: n }))),
        ...board.squares.flatMap((s) => [loc(s.name), loc(s.short)]),
        ...Object.values(board.decks).flatMap((d) => d.cards.flatMap((c) => [loc(c.text), loc(c.alt)]))
      ];
      expect(JAIL_KEYS.length).toBeGreaterThan(25);
      expect(texts.filter((x) => x && /Cruising|\btaxi|[Rr]evisi[óo]n|\btasas|\btaxas/.test(x))).toEqual([]);
      for (const k of JAIL_KEYS) expect(Object.keys(locale === 'es' ? es : gl)).toContain(`${k}@${id}`);
    });
  }
  it('each board keeps its own words, whatever the page around says', () => {
    i18n.locale = 'es';
    const jail = events.find((e) => e.kind === 'went_to_jail')!;
    setBoardVoice('usc');
    expect(describeEvent(jail, boards.default, participants, null)).toMatch(/Cruising/);
    setBoardVoice(null);
    expect(describeEvent(jail, boards.usc, participants, null)).toMatch(/revisión/);
  });
  it('t() uses the voice variant when there is one, else the plain text', () => {
    i18n.locale = 'gl';
    expect(t('game.in_jail', { voice: 'usc' })).toBe('En revisión');
    expect(t('game.in_jail')).toBe('De Cruising');
    expect(t('common.close', { voice: 'usc' })).toBe(t('common.close'));
    setBoardVoice('usc');
    expect(t('game.use_card')).toBe('Usar a carta para saír da revisión');
    setBoardVoice(null);
    expect(t('game.use_card')).toBe('Usar a carta para saír de Cruising');
  });
});

describe('bankruptcy, explained', () => {
  const people = [{ engine_id: 'a', name: 'Ana' }, { engine_id: 'b', name: 'Bea' }] as unknown as Participant[];
  const bankrupt = (data: Record<string, unknown>) => ({ seq: 1, kind: 'bankrupt', player: 'a', data, turn: 1, auto: false, at: '' }) as unknown as GameEvent;
  const withFigures = bankrupt({ creditor: 'b', cash_transferred: 695, owed: 905, had: 695, reason: 'rent' });
  it('with the figures: owed, what everything came to and what was missing', () => {
    i18n.locale = 'es';
    expect(describeEvent(withFigures, boards.default, people, 'a')).toBe(
      'Debías 905 ptas a Bea y, aun vendiendo e hipotecando todo, solo llegabas a 695 ptas (faltaban 210 ptas). Bancarrota: Bea se queda con tu dinero y tus propiedades.');
    expect(describeEvent(withFigures, boards.default, people, 'b')).toContain('Ana te debía 905 ptas');
    i18n.locale = 'gl';
    expect(describeEvent(withFigures, boards.default, people, null)).toContain('faltaban 210 ptas');
  });
  it('older games, without the figures, read as before', () => {
    i18n.locale = 'es';
    expect(describeEvent(bankrupt({ creditor: 'b', cash_transferred: 0 }), boards.default, people, null)).toBe('Ana entró en bancarrota. Sus bienes pasaron a Bea.');
  });
});

describe('a card that quotes someone', () => {
  it('keeps one pair of «» around it, with its own quotes inside', () => {
    const [deck, card] = Object.entries(boards.boyberry.decks).flatMap(([k, d]) => d.cards.map((c) => [k, c] as const)).find(([, c]) => c.alt?.es.startsWith('«'))!; // the second phrase: odd plays
    i18n.locale = 'es';
    const told = describeEvent({ seq: 3, kind: 'card_drawn', player: 'a', data: { deck, card: card.id }, turn: 1, auto: false, at: '' } as unknown as GameEvent, boards.boyberry, [{ engine_id: 'a', name: 'Ana' }] as unknown as Participant[], null)!;
    expect(told).toContain('«“');
    expect(told.match(/«/g)).toHaveLength(1);
  });
});
