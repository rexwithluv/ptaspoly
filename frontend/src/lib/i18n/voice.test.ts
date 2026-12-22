import { describe, expect, it } from 'vitest';
import { i18n, t } from './index.svelte';
import sprite from '../icons/IconSprite.svelte?raw';

/*
 * What stands on a street after four casiñas depends on the board: a church (igrexa) in the
 * Diócesis Tui-Vigo, a piso universitario on the USC campus. The texts follow the board's voice.
 */
const built = { who: 'Ana', sq: 'Catedral de Tui', level: 5 };
const cases = {
  es: { default: ['construyó una iglesia', 'Con iglesia', '1 iglesia'], usc: ['construyó un piso universitario', 'Con piso universitario', '1 piso'] },
  gl: { default: ['construíu unha igrexa', 'Con igrexa', '1 igrexa'], usc: ['construíu un piso universitario', 'Con piso universitario', '1 piso'] }
} as const;

describe('the building after four casiñas follows the board', () => {
  for (const [locale, voices] of Object.entries(cases)) {
    for (const [voice, [sentence, rent, count]] of Object.entries(voices)) {
      it(`${locale}, ${voice}`, () => {
        i18n.locale = locale as 'es' | 'gl';
        expect(t('ev.built', { ...built, voice })).toContain(sentence);
        expect(t('game.rent_hotel', { voice })).toBe(rent);
        expect(t('ev.repairs.hotels', { n: 1, voice })).toBe(count);
        // no church on the campus, no piso universitario in the diocese
        const all = ['narr.hotel', 'act.hotel', 'confirm.sell.hotel', 'err.max_level', 'err.no_hotels_left', 'boards.streets_help', 'game.level']
          .map((k) => t(k, { ...built, n: 5, pick: 0, voice })).join(' ').toLowerCase();
        expect(all).not.toContain(voice === 'usc' ? (locale === 'es' ? 'iglesia' : 'igrexa') : 'piso');
      });
    }
  }
  it('the board draws a church or a building, and both exist', () => {
    expect(sprite).toContain('id="i-church"');
    expect(sprite).toContain('id="i-hotel"');
  });
});
