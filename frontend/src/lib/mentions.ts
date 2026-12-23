/**
 * Mentions in the game chat (#217): "@bea" names someone of the game.
 *
 * The text stays plain text. A mention is an "@nick" not glued to a word before it (so
 * "ana@example.com" is not one), with the same rule as the server (services/mentions.py), and it
 * only counts when the nick is someone's in this game.
 */
import type { Participant } from './types';

/** "@nick": 3 to 20 letters a-z, digits or _, not after a letter, digit, _ or @, nor followed by more */
export const MENTION_RE = /(?<![\p{L}\p{N}_@])@([A-Za-z0-9_]{3,20})(?![A-Za-z0-9_])/gu;

export type TextPart = { text: string } | { nick: string; who: Participant };

/** The text cut into plain pieces and mentions of people of the game (nicks of nobody stay text). */
export function splitMentions(text: string, people: Participant[]): TextPart[] {
  const byNick = new Map<string, Participant>();
  for (const p of people) if (p.username) byNick.set(p.username.toLowerCase(), p);
  const out: TextPart[] = [];
  let last = 0;
  for (const m of text.matchAll(MENTION_RE)) {
    const who = byNick.get(m[1].toLowerCase());
    if (!who) continue;
    if (m.index! > last) out.push({ text: text.slice(last, m.index) });
    out.push({ nick: m[1], who });
    last = m.index! + m[0].length;
  }
  if (last < text.length) out.push({ text: text.slice(last) });
  return out;
}

/** The "@..." being written right before the caret: where its @ is and what follows it, or null. */
export function mentionQuery(text: string, caret: number): { start: number; query: string } | null {
  const m = /(?<![\p{L}\p{N}_@])@([\p{L}\p{N}_]{0,20})$/u.exec(text.slice(0, caret));
  return m ? { start: m.index, query: m[1] } : null;
}

/** letters without accents or case, for comparing names: "María" → "maria" */
const plain = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

/**
 * Who can be mentioned for what has been typed after the @: everyone of the game with a nick but
 * you, whose nick or a word of whose name starts with it. Nick matches first, then by seat.
 */
export function mentionCandidates(people: Participant[], query: string): Participant[] {
  const q = plain(query);
  const scored: [number, Participant][] = [];
  for (const p of people) {
    if (p.is_me || !p.username) continue;
    if (p.username.startsWith(q)) scored.push([0, p]);
    else if (plain(p.name).split(/[^\p{L}\p{N}]+/u).some((w) => w.startsWith(q))) scored.push([1, p]);
  }
  return scored.sort((a, b) => a[0] - b[0]).map(([, p]) => p);
}

/** The text with "@nick " in place of the "@..." being written; and where the caret goes. */
export function insertMention(text: string, start: number, caret: number, nick: string): { text: string; caret: number } {
  const rest = text.slice(caret).replace(/^[\p{L}\p{N}_]*/u, '');
  const chosen = `@${nick}${rest.startsWith(' ') ? '' : ' '}`;
  return { text: text.slice(0, start) + chosen + rest, caret: start + chosen.length + (rest.startsWith(' ') ? 1 : 0) };
}
