import { describe, expect, it } from 'vitest';
import { knownSkin, SKINS } from './theme.svelte';

describe('skins (#45)', () => {
  it('there are four, Tradicional first (the default)', () => {
    expect(SKINS).toEqual(['tradicional', 'casina', 'burbuja', 'rua']);
  });
  it('current names stay and anything else falls back to Tradicional', () => {
    for (const s of SKINS) expect(knownSkin(s)).toBe(s);
    expect(knownSkin('duro')).toBe('tradicional'); // retired in #215
    expect(knownSkin('nope')).toBe('tradicional');
    expect(knownSkin(undefined)).toBe('tradicional');
  });
});
