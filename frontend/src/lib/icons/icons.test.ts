import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { loadBoards } from '../testing/boards';

const sprite = readFileSync(join(import.meta.dirname, 'IconSprite.svelte'), 'utf8');
const symbols = new Set([...sprite.matchAll(/symbol id="i-([a-z0-9-]+)"/g)].map((m) => m[1]));

describe('icons (#105)', () => {
  it('every icon a board names is in the sprite', () => {
    const missing = Object.values(loadBoards()).flatMap((b) =>
      b.squares.filter((s) => s.icon && !symbols.has(s.icon)).map((s) => `${b.id}/${s.id}: ${s.icon}`));
    expect(missing).toEqual([]);
  });
  it('the free square: cunca in Vigo and Tui (for now), coffee at the USC cafeteria', () => {
    const boards = loadBoards();
    const free = (id: string) => boards[id].squares.find((s) => s.type === 'free')?.icon;
    expect([free('default'), free('tui'), free('usc')]).toEqual(['cunca', 'cunca', 'coffee']);
  });
});
