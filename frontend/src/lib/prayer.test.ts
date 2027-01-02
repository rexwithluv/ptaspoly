import { afterEach, describe, expect, it } from 'vitest';
import { describeEvent } from './events';
import events from './fixtures/events.json';
import { i18n } from './i18n/index.svelte';
import { loadBoards } from './testing/boards';
import type { Board, GameEvent } from './types';
import sprite from './icons/IconSprite.svelte?raw';
import { deeds, idolName, idolOf, IDOLS, idolsHere, optionOrder, prayerEventIcon, prayerIcon, QUIPS, quip, saying, timeLeft } from './prayer';

const QUESTIONS = ['purse', 'wallet', 'bus_seat', 'exam', 'change', 'kitten', 'lost_child', 'neighbour', 'tip', 'car_scratch', 'blood', 'lottery'];

describe('«Perdón divino»', () => {
  it('the good option is not always first, and each situation keeps its order', () => {
    const firsts = QUESTIONS.map((q) => optionOrder(q)[0]);
    expect(firsts).toContain('good');
    expect(firsts).toContain('bad');
    for (const q of QUESTIONS) expect(optionOrder(q)).toEqual(optionOrder(q));
  });
  it('what someone did reads as one phrase, in the second person for the reader', () => {
    expect(deeds(['purse', 'wallet', 'blood'], ['good', 'bad', 'good'], false))
      .toBe('le devolvió el bolso a una señora, se quedó el dinero de una cartera perdida y donó sangre');
    expect(deeds(['blood'], ['bad'], true)).toBe('te comiste el bocadillo de los donantes sin donar');
  });
  it('the countdown, until it is time', () => {
    const now = Date.parse('2026-12-22T10:00:00Z');
    expect(timeLeft('2026-12-22T10:09:41Z', now)).toBe('9:41');
    expect(timeLeft('2026-12-22T11:00:05Z', now)).toBe('1:00:05');
    expect(timeLeft('2026-12-22T09:59:00Z', now)).toBeNull();
    expect(timeLeft(null, now)).toBeNull();
  });
  it('with only two left, God always says the same about the same prayer, and every line is written', () => {
    expect(quip('p1', 200, true)).toBe(quip('p1', 200, true));
    for (const heard of [true, false]) {
      const said = new Set(Array.from({ length: 40 }, (_, n) => quip('p1', n * 7, heard)));
      expect(said.size).toBe(QUIPS[heard ? 'heard' : 'silent'].length);
      for (const line of said) expect(line).toMatch(/^«.+»$/);
    }
  });
});

const boards = loadBoards();

describe('who you pray to at the BoyBerry', () => {
  afterEach(() => { i18n.voice = 'default'; i18n.locale = 'es'; });
  const sayings = (idol: (typeof IDOLS)[number] | null, heard: boolean, two: boolean) =>
    new Set(Array.from({ length: 60 }, (_, n) => saying('p1', n * 7, heard, two, idol)));

  it('only there do you choose; elsewhere it is God, who speaks only with two left', () => {
    expect(idolsHere('boyberry')).toEqual(['badgyal', 'ariana', 'gaga']);
    expect(idolsHere('boyberry+grandma')).toHaveLength(3);
    expect(idolsHere('usc')).toEqual([]);
    expect(idolOf('ariana', 'usc')).toBeNull();
    expect(saying('p1', 200, true, false, null)).toBeNull();
    expect(saying('p1', 200, true, true, null)).toBe(quip('p1', 200, true));
  });
  it('the history says her name, never the one of the code', () => {
    const board = boards.boyberry as unknown as Board;
    const told = (events as unknown as (GameEvent & { board: string })[]).filter((e) => e.board === 'boyberry' && e.kind.startsWith('prayer_') && e.data.idol)
      .map((e) => [idolName(e.data.idol), describeEvent(e, board, [], null)!] as const);
    expect(new Set(told.map(([who]) => who)).size).toBe(3);
    for (const [who, text] of told) {
      expect(text).toContain(who);
      expect(text).not.toMatch(/badgyal|ariana|gaga/); // the code's names are in small letters
    }
  });
  it('the history draws who it was; the hands until somebody is chosen, and on the other boards', () => {
    for (const kind of ['prayer_started', 'prayer_answered', 'prayer_unanswered']) {
      for (const idol of IDOLS) expect(prayerEventIcon(kind, idol, 'boyberry')).toBe(prayerIcon(idol));
      expect(prayerEventIcon(kind, undefined, 'boyberry')).toBe('gaga');
      expect(prayerEventIcon(kind, undefined, 'default')).toBe('pray');
    }
    for (const kind of ['prayer_offered', 'prayer_declined']) expect(prayerEventIcon(kind, undefined, 'boyberry')).toBe('pray');
  });
  it('a prayer from before choosing existed was to Lady Gaga', () => {
    for (const said of [undefined, null, 'somebody']) expect(idolOf(said, 'boyberry')).toBe('gaga');
  });
  it('each one has her drawing, and her own answers in both languages', () => {
    i18n.voice = 'boyberry';
    for (const locale of ['es', 'gl'] as const) {
      i18n.locale = locale;
      const all: string[] = [];
      for (const idol of IDOLS) {
        expect(sprite).toContain(`id="i-${prayerIcon(idol)}"`);
        expect(idolName(idol)).toMatch(/^[A-Z]/);
        for (const heard of [true, false]) for (const two of [true, false]) {
          const said = [...sayings(idol, heard, two)];
          expect(said.length, `${idol} ${heard} ${two}`).toBeGreaterThanOrEqual(3);
          for (const line of said) expect(line).toMatch(/^«.*“.+”.*»$/); // a nod to a song, always
          all.push(...(said as string[]));
        }
      }
      expect(new Set(all).size).toBe(all.length); // nobody repeats what another says
    }
  });
});
