/* The boards as the API serves them, read from config/ (for unit tests only). */
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { parse } from 'yaml';
import type { Board, Localized, Tone } from '../types';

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
    boards[raw.id] = { id: raw.id, voice: raw.voice, tone: raw.tone, name: raw.name, groups: raw.groups, squares: raw.squares, decks };
  }
  return boards;
}

type JailFile = { fixed: string[]; jails: Record<string, { name: Localized; help: Localized; tone: Tone; jail: Corner; go_to_jail: Corner; cards: Record<string, Record<string, Localized>> }> };
type Corner = { icon: string; short: Localized; name: Localized };
export const loadJails = (): JailFile => parse(readFileSync(join(CONFIG, 'jails.yaml'), 'utf-8'));

/** the board of a game that chose another jail (#294), as with_jail() leaves it */
export function boardWithJail(board: Board, id: string): Board {
  const j = loadJails().jails[id];
  const squares = board.squares.map((s) => (s.type === 'jail' || s.type === 'go_to_jail' ? { ...s, ...j[s.type] } : s));
  const decks = Object.fromEntries(Object.entries(board.decks).map(([k, d]) => [k, { ...d, cards: d.cards.map((c) => {
    const text = j.cards[k][c.effect.type];
    return text ? { ...c, text, alt: null } : c;
  }) }]));
  return { ...board, jail: id, squares, decks };
}
