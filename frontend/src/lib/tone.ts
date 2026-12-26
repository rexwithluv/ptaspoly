import type { Tone } from './types';

export type ToneBoard = { tone?: Tone | null };
export type ToneJail = { id: string | null; tone?: Tone | null };
/** what makes a game spicy: its jail, or the streetlights */
export type ToneWhy = 'jail' | 'streetlights' | null;

/**
 * Who the game being created is for (#23). The same sum as the server's services/tone.py: a +18 board
 * is always +18, the streetlights make any other spicy, and the rest is up to the jail.
 */
export function toneOf(board: ToneBoard, jail: ToneJail | undefined, streetlights: boolean): { tone: Tone | null; why: ToneWhy } {
  if (!board.tone || board.tone === 'adult') return { tone: board.tone ?? null, why: null };
  if (streetlights) return { tone: 'spicy', why: 'streetlights' };
  const tone = (jail?.id ? jail.tone : null) ?? board.tone;
  return { tone, why: tone === 'spicy' ? 'jail' : null };
}
