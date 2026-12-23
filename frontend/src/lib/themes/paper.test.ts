import { describe, expect, it } from 'vitest';

/** Tradicional keeps the board and the deeds as printed paper in the dark. Whatever is painted with the
 *  paper's colours needs the class `paper`, which brings the dark ink; without it, cream on cream. */
const sources = Object.entries(import.meta.glob('/src/**/*.svelte', { query: '?raw', import: 'default', eager: true }) as Record<string, string>);
const PAINTED = /([^{};]+)\{[^{}]*background(?:-color)?:\s*var\(--(?:sq|center)-bg/g;

describe('paper', () => {
  const painted = sources.filter(([, src]) => src.match(PAINTED));

  it('there are painted papers to check', () => expect(painted.length).toBeGreaterThan(5));
  it.each(painted)('%s marks its paper', (_file, src) => {
    const markup = src.replace(/<style[\s\S]*<\/style>/, '');
    expect(markup).toMatch(/class="[^"]*\bpaper\b|class:paper/);
  });
});
