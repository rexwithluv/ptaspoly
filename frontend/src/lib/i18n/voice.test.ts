import { describe, expect, it } from 'vitest';
import { i18n, t } from './index.svelte';
import { es } from './es';
import { gl } from './gl';
import { lampIcon, topBuildingIcon } from '../icons/square-icon';
import sprite from '../icons/IconSprite.svelte?raw';

/*
 * What stands on a street after four casiñas depends on the board: a church (igrexa) in the
 * Diócesis Tui-Vigo, a piso universitario on the USC campus. The texts follow the board's voice.
 */
const built = { who: 'Ana', sq: 'Catedral de Tui', level: 5 };
const cases = {
  es: { default: ['construyó una iglesia', 'Con iglesia', '1 iglesia'], usc: ['construyó un piso universitario', 'Con piso universitario', '1 piso'], boyberry: ['abre un gloryhole', 'Con gloryhole', '1 gloryhole'] },
  gl: { default: ['construíu unha igrexa', 'Con igrexa', '1 igrexa'], usc: ['construíu un piso universitario', 'Con piso universitario', '1 piso'], boyberry: ['abre un gloryhole', 'Con gloryhole', '1 gloryhole'] }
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
        if (voice !== 'default') expect(all).not.toMatch(/iglesia|igrexa/);
        if (voice !== 'usc') expect(all).not.toContain('piso');
      });
    }
  }
  it('each board draws its own building, and all of them exist', () => {
    expect([null, 'usc', 'boyberry'].map(topBuildingIcon)).toEqual(['church', 'hotel', 'gloryhole']);
    for (const icon of ['church', 'hotel', 'gloryhole', lampIcon(null), lampIcon('boyberry')]) expect(sprite).toContain(`id="i-${icon}"`);
  });

  /* wherever the campus has its own word for the building, the BoyBerry needs one too, and every one of
     its texts must be a variant of a text that exists, in both languages */
  it('the BoyBerry speaks its own way in Spanish and Galician', () => {
    const own = (d: object) => Object.keys(d).filter((k) => k.endsWith('@boyberry')).sort();
    expect(own(es).length).toBeGreaterThan(90);
    expect(own(gl)).toEqual(own(es));
    for (const [dict, church] of [[es, /iglesia/i], [gl, /igrexa/i]] as const) {
      const d = dict as Record<string, unknown>;
      for (const k of own(dict)) expect(d[k.replace('@boyberry', '')], k).toBeTruthy();
      for (const [k, v] of Object.entries(d)) {
        if (!k.includes('@') && church.test(String(v)) && d[`${k}@usc`]) expect(d[`${k}@boyberry`], k).toBeTruthy();
        if (k.endsWith('@boyberry')) expect(String(v), k).not.toMatch(/iglesia|igrexa|farola \$|piso/i);
      }
    }
  });
});
