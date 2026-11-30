import { describe, expect, it } from 'vitest';
import { knownSkin, SKINS } from './theme.svelte';

describe('skins (#45)', () => {
  it('there are five, Tradicional first (the default)', () => {
    expect(SKINS).toEqual(['tradicional', 'casina', 'duro', 'burbuja', 'rua']);
  });
  it('retired skins move to the closest new one', () => {
    expect(knownSkin('ria')).toBe('casina');
    expect(knownSkin('minimal')).toBe('rua');
    expect(knownSkin('moderno')).toBe('rua');
  });
  it('current names stay and anything else falls back to Tradicional', () => {
    for (const s of SKINS) expect(knownSkin(s)).toBe(s);
    expect(knownSkin('nope')).toBe('tradicional');
    expect(knownSkin(undefined)).toBe('tradicional');
  });
});
