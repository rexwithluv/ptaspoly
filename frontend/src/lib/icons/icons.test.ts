import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { loadBoards, loadJails } from '../testing/boards';
import { deckIcon, iconOf } from './square-icon';

const sprite = readFileSync(join(import.meta.dirname, 'IconSprite.svelte'), 'utf8');
const symbols = new Set([...sprite.matchAll(/symbol id="i-([a-z0-9-]+)"/g)].map((m) => m[1]));

const SRC = join(import.meta.dirname, '..', '..');
const sources = (readdirSync(SRC, { recursive: true }) as string[]).filter((f) => /\.(svelte|ts)$/.test(f) && !f.includes('.test.'));

describe('icons (#105)', () => {
  it('every icon the app names in its code is in the sprite', () => {
    const missing = sources.flatMap((f) => {
      const text = readFileSync(join(SRC, f), 'utf8');
      const names = [...text.matchAll(/<Icon name="([a-z0-9-]+)"/g), ...text.matchAll(/#i-([a-z0-9-]+)/g)].map((m) => m[1]);
      return names.filter((n) => !symbols.has(n)).map((n) => `${f}: ${n}`);
    });
    expect(missing).toEqual([]);
  });
  it('every icon a board names is in the sprite', () => {
    const missing = Object.values(loadBoards()).flatMap((b) =>
      b.squares.filter((s) => s.icon && !symbols.has(s.icon)).map((s) => `${b.id}/${s.id}: ${s.icon}`));
    expect(missing).toEqual([]);
  });
  it('every icon of the other jails is in the sprite (#294)', () => {
    const named = Object.values(loadJails().jails).flatMap((j) => [j.jail.icon, j.go_to_jail.icon]);
    expect(named.filter((n) => !symbols.has(n))).toEqual([]);
  });
  it('each board its own icons: cunca in Vigo, coffee, exam, cap and bottle in the USC', () => {
    const boards = loadBoards();
    const free = (id: string) => boards[id].squares.find((s) => s.type === 'free')?.icon;
    expect([free('default'), free('usc')]).toEqual(['cunca', 'coffee']);
    const usc = (type: string) => boards.usc.squares.find((s) => s.type === type)?.icon;
    expect([usc('jail'), usc('community'), usc('chance')]).toEqual(['exam', 'cap', 'bottle']);
  });
});

describe('square icons', () => {
  it('falls back to one per type', () => {
    expect(iconOf({ type: 'jail' })).toBe('lamp');
    expect(iconOf({ type: 'free', icon: 'coffee' })).toBe('coffee');
  });
  it('a deck shows the icon of its squares on that board', () => {
    expect(deckIcon([{ type: 'go' }, { type: 'community', icon: 'cap' }], 'community')).toBe('cap');
    expect(deckIcon([{ type: 'go' }], 'chance')).toBe('star');
  });
});
