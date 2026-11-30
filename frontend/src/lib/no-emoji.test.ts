import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { es } from './i18n/es';
import { gl } from './i18n/gl';

// No emoji anywhere in the app's own texts and components (#105): small icons come from the
// sprite (lib/icons/IconSprite.svelte) through <Icon>. Typographic arrows (→ ↑ ⇄) and ✓ are text.
const EMOJI = /\p{Extended_Pictographic}/u;
const SAMPLE = new Proxy({}, { get: () => 3 });

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === 'fixtures' ? [] : files(path);
    return /\.(svelte|ts)$/.test(name) && !/\.test\.ts$/.test(name) ? [path] : [];
  });
}

describe('no emoji (#105)', () => {
  for (const [lang, dict] of Object.entries({ es, gl })) {
    it(`${lang}: no text has an emoji`, () => {
      const bad = Object.entries(dict)
        .map(([k, v]) => [k, typeof v === 'function' ? (v as (p: object) => string)(SAMPLE) : v] as const)
        .filter(([, text]) => typeof text === 'string' && EMOJI.test(text));
      expect(bad).toEqual([]);
    });
  }
  it('no component or module has one', () => {
    const root = join(__dirname, '..');
    const bad = files(root).filter((f) => EMOJI.test(readFileSync(f, 'utf8'))).map((f) => f.slice(root.length + 1));
    expect(bad).toEqual([]);
  });
});
