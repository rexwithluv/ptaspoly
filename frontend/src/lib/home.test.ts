import { afterEach, describe, expect, it } from 'vitest';
import { agoText, drizzles, headline, place, SAYS, type NewsItem, type PlazaPerson, type Who } from './home';
import { es } from './i18n/es';
import { gl } from './i18n/gl';
import { i18n } from './i18n/index.svelte';

const who = (name: string, me = false): Who => ({ id: 1, me, name, address: 'n', piece: 'polbo', color: '#0072b2' });
const item = (kind: string, more: Partial<NewsItem> = {}): NewsItem => ({
  id: '1', kind, who: who('Bea'), other: null, game: { id: 'g', name: 'Os xoves' }, voice: 'default', square: { es: 'Tide', gl: 'Tide' },
  count: 1, amount: 450, at: '2026-12-24T10:00:00', reactions: { viva: 0, jaja: 0, pesame: 0, mine: null }, ...more
});
const person = (id: number, more: Partial<PlazaPerson> = {}): PlazaPerson => ({
  id, name: `P${id}`, address: 'n', piece: 'polbo', color: '#0072b2', friend: true, waits: null, shared: null, says: null, ...more
});
const T = { id: 'g', name: 'Os xoves' };
const DAY = new Date(2026, 11, 24, 12);

afterEach(() => { i18n.locale = 'es'; });

describe('the headlines of O Xornal', () => {
  it('tell each thing, and speak to you when it is yours or against you', () => {
    expect(headline(item('built'))).toBe('Bea levanta una iglesia en Tide');
    expect(headline(item('built', { who: who('Ana', true) }))).toBe('Levantas una iglesia en Tide');
    expect(headline(item('built', { voice: 'usc' }))).toBe('Bea levanta un piso universitario en Tide');
    expect(headline(item('group_built'))).toBe('Bea levanta una iglesia en Tide');
    expect(headline(item('group_built', { count: 3 }))).toBe('Bea levanta 3 iglesias de una vez');
    expect(headline(item('paid', { other: who('Cris') }))).toBe('Bea le cobra 450 ptas a Cris en Tide');
    expect(headline(item('paid', { other: who('Ana', true) }))).toBe('Bea te cobra 450 ptas en Tide');
    expect(headline(item('bankrupt', { other: who('Ana', true) }))).toBe('Bea se arruina y te lo quedas todo');
  });

  it('of a game you do not play, neither its name nor who else was there', () => {
    expect(headline(item('game_finished', { game: null }))).toBe('Bea gana una partida');
    expect(headline(item('paid', { game: null }))).toBe('Bea cobra 450 ptas de alquiler en Tide');
  });

  it('every kind has its text in both languages, said by you and about you', () => {
    for (const locale of ['es', 'gl'] as const) {
      i18n.locale = locale;
      for (const kind of ['game_finished', 'bankrupt', 'built', 'group_built', 'paid', 'resigned', 'auction_won', 'trade_executed']) {
        const cases = [kind === 'trade_executed' ? { other: who('Cris') } : {}, { who: who('Ana', true), other: who('Bea') }, ...(['bankrupt', 'paid', 'trade_executed'].includes(kind) ? [{ other: who('Ana', true) }] : [])];
        for (const more of cases) expect(headline(item(kind, { count: 2, ...more }))).not.toMatch(/home\.|undefined|null|NaN/);
      }
    }
  });

  it('say how long ago, and the day when it is not from today', () => {
    const now = new Date('2026-12-24T12:00:00Z').getTime();
    expect(agoText('2026-12-24T11:59:30', now)).toBe('ahora mismo');
    expect(agoText('2026-12-24T11:40:00', now)).toBe('hace 20 min');
    expect(agoText('2026-12-24T09:00:00', now)).toBe('hace 3 h');
    expect(agoText('2026-12-23T11:00:00', now)).toBe('ayer');
  });
});

describe('the square', () => {
  it('gives the big places to who has something to say, three at most', () => {
    const seen = place([person(1, { waits: T }), person(2), person(3, { says: 'bankrupt' }), person(4, { says: 'paid' }), person(5, { says: 'built' })], DAY, false);
    expect(seen.map((p) => p.id)).toEqual([1, 3, 4, 2, 5]);
    expect(seen.map((p) => Boolean(p.line))).toEqual([true, true, true, false, false]);
    expect(place([person(1, { waits: T })], DAY, false)).toEqual(place([person(1, { waits: T })], new Date(2026, 11, 24, 20), false));
  });

  it('one voice asks for each game, the others tell their news', () => {
    const seen = place([person(1, { waits: T }), person(2, { waits: T }), person(3, { waits: T, says: 'bankrupt' })], DAY, false);
    expect(seen.map((p) => p.id)).toEqual([1, 3, 2]);
    expect(seen[1].line).toBe(es[`home.say.bankrupt.${seen[1].line === es['home.say.bankrupt.0'] ? 0 : 1}`]);
    expect(seen[2].line).toBe('');
  });

  it('is quiet without news, save for one voice at night from a table of yours', () => {
    expect(place([person(1), person(2, { shared: T })], DAY, false).every((p) => !p.line)).toBe(true);
    expect(place([person(1), person(2, { shared: T })], DAY, true).map((p) => [p.id, p.line])).toEqual([[2, '¿Una más?'], [1, '']]);
    expect(place([person(1)], DAY, true)[0].line).toBe('');
    expect(place([], DAY, true)).toEqual([]);
  });

  it('has every line in both languages, short enough for a phone', () => {
    for (const [what, n] of Object.entries(SAYS)) for (let i = 0; i < n; i++) for (const dict of [es, gl] as unknown as Record<string, string>[]) {
      expect(dict[`home.say.${what}.${i}`]?.length, `${what}.${i}`).toBeLessThanOrEqual(20);
    }
  });

  it('drizzles some days, not most', () => {
    const wet = Array.from({ length: 365 }, (_, i) => drizzles(new Date(2026, 0, 1 + i))).filter(Boolean).length;
    expect(wet).toBeGreaterThan(30);
    expect(wet).toBeLessThan(100);
  });
});
