import { describe, expect, it } from 'vitest';
import { es } from './es';
import { gl } from './gl';

// any parameter a text asks for gets a value (3: a number that also reads well as a name or count)
const SAMPLE = new Proxy({}, { get: () => 3 });

describe('translations', () => {
  it('Galician has exactly the same keys as Spanish', () => {
    const esKeys = Object.keys(es).sort();
    const glKeys = Object.keys(gl).sort();
    expect(glKeys.filter((k) => !(k in es))).toEqual([]);
    expect(esKeys.filter((k) => !(k in gl))).toEqual([]);
  });

  for (const [lang, dict] of Object.entries({ es, gl })) {
    it(`${lang}: every text is finished (no empty strings, undefined, NaN or drafting notes)`, () => {
      const bad: string[] = [];
      for (const [key, value] of Object.entries(dict)) {
        const text = typeof value === 'function' ? (value as (p: object) => string)(SAMPLE) : value;
        if (typeof text !== 'string' || !text.trim() || /undefined|NaN|\[object|TODO|FIXME/.test(text)) bad.push(`${key}: ${text}`);
      }
      expect(bad).toEqual([]);
    });
    it(`${lang}: amounts are always "ptas", never "N pesetas"`, () => {
      const bad = Object.entries(dict)
        .map(([key, value]) => [key, typeof value === 'function' ? (value as (p: object) => string)(SAMPLE) : value] as const)
        .filter(([, text]) => typeof text === 'string' && /\d\s*pesetas\b/.test(text));
      expect(bad).toEqual([]);
    });
  }
});
