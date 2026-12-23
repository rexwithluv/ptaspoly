/*
 * The header inside a game (proposal A, «La barra lo cuenta»): the game page fills this in and the
 * layout draws it, so the header says which game you are in and whose turn it is, always in view.
 */

import type { Snippet } from 'svelte';

export type GameBarWho = { name: string; piece: string; color: string; bot?: boolean };

export type GameBar = {
  /** null outside a game: the layout draws the usual header */
  name: string | null;
  /** «Ronda 3 · Diócesis Tui-Vigo» */
  sub: string;
  /** a running game: the turn strip shows */
  active: boolean;
  /** it is your turn */
  mine: boolean;
  /** whose turn it is (you, when `mine`) */
  who: GameBarWho | null;
  deadline: string | null;
  /** the whole turn, for the bar that empties on a desktop */
  timeoutMs: number;
  /** goes up by one when your turn starts: the strip lights up once */
  flash: number;
  /** phones: the game's tools (zoom, 3D, help) drawn in the header, out of the board's way */
  tools: Snippet | null;
};

export const gameBar = $state<GameBar>({ name: null, sub: '', active: false, mine: false, who: null, deadline: null, timeoutMs: 0, flash: 0, tools: null });

export function setGameBar(bar: Omit<GameBar, 'flash' | 'tools'> & { tools?: Snippet | null }) {
  Object.assign(gameBar, bar);
}

export function clearGameBar() {
  Object.assign(gameBar, { name: null, sub: '', active: false, mine: false, who: null, deadline: null, timeoutMs: 0, tools: null });
}

/** Your turn has just started: light the strip up once. */
export function flashGameBar() {
  gameBar.flash += 1;
}
