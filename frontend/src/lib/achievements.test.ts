import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';
import { almostOf, byFamily, countText, didOf, levelsText, lineOf, mineOf, nameOf, progressOf, type Item } from './achievements';
import { headline, newsPath, newsPlace, type NewsItem, type Who } from './home';
import { es } from './i18n/es';
import { gl } from './i18n/gl';
import { i18n } from './i18n/index.svelte';
import { iconAt, ICON_OF, ICONS_BY_LEVEL, MEDAL_ICONS } from './icons/medals';
import { COVERS, PRIZE_COVERS } from './profile';

const read = (...path: string[]) => readFileSync(join(import.meta.dirname, ...path), 'utf8');
const server = read('..', '..', '..', 'backend', 'src', 'ptaspoly_api', 'services', 'achievements.py');
const families = server.slice(server.indexOf('FAMILIES:'), server.indexOf('BY_KEY ='));
const KEYS = [...families.matchAll(/(?:_n|_t|Def|_wins|_berry)\("(\w+)"/g)].map((m) => m[1]);
const FAMILIES = [...families.matchAll(/^ {4}"(\w+)": \[/gm)].map((m) => m[1]);
const PRIZES = [...server.matchAll(/\("\w+", \d\): \("(\w+)", "(\w+)"\)/g)].map((m) => [m[1], m[2]]);
const sprite = read('icons', 'IconSprite.svelte');

const item = (more: Partial<Item>): Item => ({ key: 'night_owl', secret: false, goals: [1], level: 0, value: 0, less: false, claim: [], prizes: [], at: null, detail: null, ...more });
afterEach(() => { i18n.locale = 'es'; });

describe('achievements (v3)', () => {
  it('each one of the server has its name, its explanation and its drawing', () => {
    expect(KEYS.length).toBeGreaterThan(80);
    expect(FAMILIES.length).toBe(9);
    for (const dict of [es, gl] as Record<string, unknown>[]) {
      expect(KEYS.filter((k) => !dict[`ach.${k}`] || !dict[`ach.${k}.how`])).toEqual([]);
      expect(FAMILIES.filter((f) => !dict[`ach.family.${f}`])).toEqual([]);
      expect(PRIZES.filter(([kind, id]) => !dict[`${kind}.${id}`])).toEqual([]);
    }
    expect(Object.keys(ICON_OF).sort()).toEqual([...KEYS].sort());
    expect(Object.values(ICON_OF).filter((i) => !MEDAL_ICONS[i] && !sprite.includes(`id="i-${i}"`))).toEqual([]);
    expect(new Set(Object.values(ICON_OF)).size).toBe(KEYS.length); // no two alike
    const used = [...Object.values(ICON_OF), ...Object.values(ICONS_BY_LEVEL).flat()];
    expect(Object.keys(MEDAL_ICONS).filter((i) => !used.includes(i))).toEqual([]);
    expect(Object.values(MEDAL_ICONS).filter((s) => /#[0-9a-f]{3,6}/i.test(s))).toEqual([]); // the theme's colours only
  });
  it('some change their drawing with the level, and say what that level asks for', () => {
    for (const [key, all] of Object.entries(ICONS_BY_LEVEL)) {
      expect(all[0]).toBe(ICON_OF[key]);
      expect(all.filter((i) => !MEDAL_ICONS[i] && !sprite.includes(`id="i-${i}"`))).toEqual([]);
      expect(new Set(all).size).toBe(all.length);
    }
    expect([0, 1, 2, 9].map((lv) => iconAt('in_galician', lv))).toEqual(['vella', 'vella', 'vella_fala', 'vella_fala']);
    expect([iconAt('night_owl', 3), iconAt('nothing')]).toEqual(['owl', undefined]);
    expect([1, 2].map((level) => didOf(item({ key: 'in_galician', goals: [50, 500], level })).slice(0, 15))).toEqual(['Juega 50 turnos', 'Juega 500 turno']);
  });
  it('the covers that are won are the ones the server gives', () => {
    expect(PRIZES.filter(([kind]) => kind === 'cover').map(([, id]) => id).sort()).toEqual([...PRIZE_COVERS].sort());
    expect(COVERS.filter((c) => (PRIZE_COVERS as readonly string[]).includes(c))).toEqual([]);
  });
  it('«Te falta poco»: at least half way, nearest first, and never a secret', () => {
    const page = (...items: Partial<Item>[]) => ({ families: [{ id: 'x', items: [...items.map(item), { key: null, secret: true as const }] }] }) as unknown as Parameters<typeof almostOf>[0];
    expect(almostOf(page(
      { key: 'houses', goals: [50, 200], value: 30 }, { key: 'rents', goals: [10, 100], level: 1, value: 90 }, { key: 'late_nights', goals: [15], value: 7 },
      { key: 'night_owl', goals: [1], value: 0 }, { key: 'done', goals: [5], level: 1, value: 9 }, { key: 'hush', secret: true, goals: [10], value: 9 }, { key: 'quick', less: true, goals: [30], value: 20 }
    ))).toEqual([{ key: 'rents', value: 90, goal: 100 }, { key: 'houses', value: 30, goal: 50 }]);
    expect(almostOf(page(...[6, 7, 8, 9].map((value) => ({ key: `k${value}`, goals: [10], value })))).map((a) => a.value)).toEqual([9, 8, 7]);
  });
  it('the ones that are counted say what is counted', () => {
    const counted = [...families.matchAll(/(?:_n|_t|Def)\("(\w+)"[^\n]*/g)].filter((m) => /levels=\((?!1,\))|\(\d{2,}, |, \d+\),$/.test(m[0])).map((m) => m[1]);
    expect(counted.length).toBeGreaterThan(10);
    expect(counted.filter((k) => !(`ach.unit.${k}` in es))).toEqual([]);
    expect(levelsText(item({ key: 'rents', goals: [10000, 50000, 200000] }))).toBe('Niveles: 10.000 · 50.000 · 200.000 ptas');
    expect([levelsText(item({})), levelsText(item({ key: 'rainbow', goals: [8, 9] }))]).toEqual(['', '']);
    expect(countText('late_nights', 7, 15)).toBe('7 de 15 noches');
    expect(countText('rents', 12500, 50000)).toBe('12.500 de 50.000 ptas');
  });
  it('the line under its name: to claim, done, how far or how it is done', () => {
    expect(lineOf(item({}))).toBe('Juega un turno entre las 2 y las 5 de la mañana.');
    expect(lineOf(item({ level: 1, claim: [1] }))).toBe('Por reclamar');
    expect(lineOf(item({ level: 1 }))).toBe('Conseguido');
    const nights = { key: 'late_nights', goals: [5, 15, 40] };
    expect(lineOf(item(nights))).toBe('Juega de madrugada en noches distintas.');
    expect(lineOf(item({ ...nights, level: 1, value: 7 }))).toBe('7 de 15 noches');
    expect(lineOf(item({ key: 'fast_lane', goals: [60, 40, 25], less: true, value: 71 }))).toBe('Tu mejor marca: 71 turnos');
  });
  it('somebody else\'s, by families, with how many secret ones you do not know', () => {
    const m = (key: string | null, family: string) => ({ key, family, secret: family === 'secret', level: 1, of: key ? 1 : null });
    expect(byFamily([m('night_owl', 'clock'), m('rooster', 'clock'), m('houses', 'bricks'), m('vip', 'secret'), m(null, 'secret'), m(null, 'secret')])
      .map((f) => [f.id, f.known.map((k) => k.key), f.unknown])).toEqual([['clock', ['night_owl', 'rooster'], 0], ['bricks', ['houses'], 0], ['secret', ['vip'], 2]]);
  });
  it('how you stand with one that somebody else has', () => {
    const nights = { key: 'late_nights', goals: [5, 15, 40] };
    expect(mineOf(item({ level: 1 }))).toEqual({ got: true, line: '' });
    expect(mineOf(item({ ...nights, level: 2, value: 20 }))).toEqual({ got: true, line: 'Nivel 2 de 3' });
    expect(mineOf(item({ ...nights, value: 3 }))).toEqual({ got: false, line: 'Vas por 3 de 5 noches' });
    expect(mineOf(item(nights))).toEqual({ got: false, line: '' });
    expect(mineOf(item({ key: 'fast_lane', goals: [60, 40, 25], less: true, value: 71 }))).toEqual({ got: false, line: 'Tu mejor marca: 71 turnos' });
  });
  it('does not count what is not more of the same', () => {
    expect(progressOf(item({ key: 'siesta', goals: [10], value: 4 }))).toEqual({ value: 4, goal: 10 });
    expect(progressOf(item({ key: 'rainbow', goals: [8, 9], level: 1, value: 8 }))).toBeNull();
    expect(progressOf(item({ key: 'trades', goals: [1, 10, 50] }))).toBeNull();
    expect(progressOf(item({ key: 'siesta', goals: [10], value: 10, level: 1 }))).toBeNull();
  });
  it('tells what you did when it knows something else', () => {
    expect(didOf(item({ detail: { time: '3:12' } }))).toBe('Jugaste un turno a las 3:12.');
    expect(didOf(item({ key: 'palindrome', detail: { cash: 1221 } }))).toBe('Terminaste un turno con 1.221 ptas.');
    expect(didOf(item({}))).toBe('Juega un turno entre las 2 y las 5 de la mañana.');
  });
});

describe('achievements in O Xornal', () => {
  const who = (name: string, me = false): Who => ({ id: me ? null : 7, me, name, address: 'n', piece: 'polbo', color: '#0072b2' });
  const news = (more: Partial<NewsItem>): NewsItem => ({
    id: 'a1', kind: 'achievement', who: who('Cris'), other: null, game: null, voice: 'default', square: null, count: 1, amount: 0, at: '2026-12-24T10:00:00',
    reactions: { viva: 0, jaja: 0, pesame: 0, mine: null }, achievement: { key: 'night_owl', secret: false, detail: { time: '3:12' } }, ...more
  });
  it('say which one, its level and what they did', () => {
    expect(headline(news({}))).toBe('Cris consigue el logro «Ave nocturna»');
    expect(headline(news({ count: 2, who: who('Ana', true) }))).toBe('Consigues el logro «Ave nocturna», nivel 2');
    expect([newsPlace(news({})), newsPath(news({}))]).toEqual(['Jugó un turno a las 3:12', '/friends/7']);
    expect([newsPlace(news({ who: who('Ana', true) })), newsPath(news({ who: who('Ana', true) }))]).toEqual(['Jugaste un turno a las 3:12', '/achievements']);
  });
  it('a secret one keeps its secret', () => {
    const secret = news({ achievement: { key: null, secret: true, detail: null } });
    expect(headline(secret)).toBe('Cris consigue un logro secreto');
    expect(newsPlace(secret)).toBe('');
    i18n.locale = 'gl';
    expect(headline(secret)).toBe('Cris consegue un logro segredo');
    expect(nameOf('rooster')).toBe('Co galo');
  });
});
