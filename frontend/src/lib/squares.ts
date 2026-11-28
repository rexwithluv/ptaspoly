import { getContext, setContext } from 'svelte';
import type { Board } from './types';

/** Theme-aware colour of a property group (themes can recolour groups with --g1…--gN). */
export function groupColor(board: Board | null | undefined, groupId?: string | null): string {
  const i = board?.groups.findIndex((g) => g.id === groupId) ?? -1;
  return i >= 0 && board ? `var(--g${i + 1}, ${board.groups[i].color})` : 'var(--muted)';
}

const KEY = Symbol('open-square');

/** The game page lets any square chip inside it open the square's sheet. */
export function provideSquareOpener(open: (squareId: string) => void) {
  setContext(KEY, open);
}

export function squareOpener(): ((squareId: string) => void) | undefined {
  return getContext(KEY);
}

/** Square mentions inside event texts: "\u0001<square id>\u0002". */
export const CHIP = (id: string) => `\u0001${id}\u0002`;
export const CHIP_RE = /\u0001([^\u0002]+)\u0002/g;
