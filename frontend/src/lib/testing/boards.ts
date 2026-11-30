/* The boards as the API serves them, read from config/ (for unit tests only). */
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { parse } from 'yaml';
import type { Board } from '../types';

const CONFIG = join(import.meta.dirname, '../../../../config');

export function loadBoards(): Record<string, Board> {
  const boards: Record<string, Board> = {};
  for (const file of readdirSync(join(CONFIG, 'boards')).filter((f) => f.endsWith('.yaml'))) {
    const raw = parse(readFileSync(join(CONFIG, 'boards', file), 'utf-8'));
    const decks: Board['decks'] = {};
    for (const [key, deckFile] of Object.entries(raw.decks as Record<string, string>)) {
      const deck = parse(readFileSync(join(CONFIG, 'cards', deckFile), 'utf-8'));
      decks[key] = { id: deck.id, name: deck.name, cards: deck.cards };
    }
    boards[raw.id] = { id: raw.id, voice: raw.voice, name: raw.name, groups: raw.groups, squares: raw.squares, decks };
  }
  return boards;
}
