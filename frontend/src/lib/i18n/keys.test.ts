import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { es } from './es';
import { gl } from './gl';

// Every literal key the code asks for (t('…'), errorMessage codes aside) exists in the
// dictionary, so the screen never shows a raw key like "profile.saevd".
const SRC = join(__dirname, '..', '..');

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === 'i18n' || name === 'fixtures' ? [] : files(path);
    return /\.(svelte|ts)$/.test(name) && !/\.test\.ts$/.test(name) ? [path] : [];
  });
}

describe('translation keys used in the code', () => {
  it('all exist in Spanish (and so in Galician)', () => {
    const missing: string[] = [];
    let seen = 0;
    for (const file of files(SRC)) {
      const code = readFileSync(file, 'utf8');
      for (const m of code.matchAll(/\bt\(\s*'([a-z0-9_]+(?:\.[a-z0-9_]+)+)'/g)) {
        seen++;
        if (!(m[1] in es)) missing.push(`${file.slice(SRC.length + 1)}: ${m[1]}`);
      }
    }
    expect(seen).toBeGreaterThan(300); // the scan really looks at the code
    expect(missing).toEqual([]);
  });

  it('dynamic keys built from a prefix have at least one entry', () => {
    const missing: string[] = [];
    for (const file of files(SRC)) {
      const code = readFileSync(file, 'utf8');
      for (const m of code.matchAll(/\bt\(\s*`([a-z0-9_.]+)\.\$\{/g)) {
        if (!Object.keys(es).some((k) => k.startsWith(`${m[1]}.`))) missing.push(`${file.slice(SRC.length + 1)}: ${m[1]}.*`);
      }
    }
    expect(missing).toEqual([]);
  });

  it('a text with a gap to fill is a function: «{n}» would be read as it is', () => {
    for (const dict of [es, gl]) expect(Object.entries(dict).filter(([, v]) => typeof v === 'string' && /\{\w+\}/.test(v)).map(([k]) => k)).toEqual([]);
  });
});
