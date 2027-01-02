import { base } from '$app/paths';
import { api } from './api';
import { t } from './i18n/index.svelte';
import { liveUpdates } from './live';
import { play } from './sound';
import { notice } from './toast.svelte';

/** A row of `GET /games`: one of your games, as the list and the header show it. */
export type GameRow = {
  id: string; name: string; status: string; my_turn: boolean; turn_deadline: string | null; turn_number: number;
  current_player: string | null; players: string[]; winner: string | null;
  unread: number; unread_messages: number; open_auctions: number; incoming_trades: number;
  /** the bank plays your turns in this game («Jugar en automático»), by hand or after a turn ran out */
  autopilot?: boolean;
  /** on hold: nobody plays until somebody comes back */
  paused?: boolean;
  /** a practice game (v3): nobody waits for you in it */
  practice?: boolean;
  /** running games only: your cash and place by net worth among the players still in */
  my_cash: number | null; my_rank: number | null; players_in: number | null;
  /** the board's group colours, for the little board drawn on each card */
  board_colors: string[];
  /** the board's picture for the middle of the little board (an icon of the sprite) */
  board_emblem?: string | null;
};

/** It is your turn and you play it yourself: on autopilot the bank plays it, nothing to tell you, and
 *  in a practice game it is always your turn. */
export const waitsForYou = (g: Pick<GameRow, 'my_turn' | 'autopilot' | 'practice'>) => g.my_turn && !g.autopilot && !g.practice;

/** Your games, kept fresh while the app is open (issue #53). */
export const turns = $state<{ games: GameRow[]; loaded: boolean }>({ games: [], loaded: false });

const key = (g: GameRow) => `${g.id}:${g.turn_number}`;

/**
 * Tell the player when a game *becomes* their turn while they are somewhere else in the app
 * (the games list, another game): a chime (if sounds are on) and a toast that opens it. The
 * game on screen is left alone (it shows its own "your turn"), and so are games that were
 * already waiting when the app opened. With several tabs open only one of them says it.
 */
function announce(game: GameRow) {
  try {
    const mark = `ptaspoly.turn.${game.id}`;
    if (localStorage.getItem(mark) === key(game)) return; // another tab already did
    localStorage.setItem(mark, key(game));
  } catch {
    /* storage unavailable: say it anyway */
  }
  play('chime');
  notice({ label: t('turns.label', { n: 1 }), title: game.name, href: `${base}/games/${game.id}`, icon: 'dice' });
}

function badge(n: number) {
  // app icon badge of the installed app
  const nav = navigator as Navigator & { setAppBadge?: (n: number) => Promise<void>; clearAppBadge?: () => Promise<void> };
  if (n) nav.setAppBadge?.(n).catch(() => {});
  else nav.clearAppBadge?.().catch(() => {});
}

/** Start watching (from the layout, while signed in). `onScreen` is the game being looked at. */
export function watchTurns(onScreen: () => string | null): () => void {
  let known: Set<string> | null = null; // turns already waiting: no news
  let stopped = false;
  const refresh = async () => {
    const rows = await api<GameRow[]>('/games').catch(() => null);
    if (!rows || stopped) return;
    turns.games = rows;
    turns.loaded = true;
    const mine = rows.filter(waitsForYou);
    if (known) {
      for (const g of mine) if (!known.has(key(g)) && g.id !== onScreen()) announce(g);
    }
    known = new Set(mine.map(key));
    badge(mine.length);
  };
  refresh();
  let pending: ReturnType<typeof setTimeout> | null = null;
  const stop = liveUpdates(() => {
    pending ??= setTimeout(() => { pending = null; refresh(); }, 300);
  });
  return () => {
    stopped = true;
    if (pending) clearTimeout(pending);
    stop();
  };
}
