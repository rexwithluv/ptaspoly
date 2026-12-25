/*
 * The prizes of a finished game (v3): what each player stood out for. Only when one player alone did it
 * the most, and enough of it to be worth telling. Everybody gets one before anybody gets two. Pure.
 */
import { loc } from './i18n/index.svelte';
import type { Board, GameNumbers, GameStats } from './types';

type Key = 'rent' | 'top_rent' | 'rent_paid' | 'built' | 'jailed' | 'doubles' | 'trades' | 'auctions' | 'taxes';
export type Prize = { key: Key; icon: string; player: number; n: number };

/** in order of how much fun they are to win; `least`: from here on it is worth a prize */
const PRIZES: { key: Key; icon: string; least: number }[] = [
  { key: 'rent', icon: 'coins', least: 100 },
  { key: 'top_rent', icon: 'spark', least: 100 },
  { key: 'jailed', icon: 'lamp', least: 2 },
  { key: 'built', icon: 'house', least: 3 },
  { key: 'rent_paid', icon: 'broke', least: 100 },
  { key: 'doubles', icon: 'dice', least: 3 },
  { key: 'trades', icon: 'swap', least: 2 },
  { key: 'auctions', icon: 'gavel', least: 2 },
  { key: 'taxes', icon: 'seal', least: 300 }
];

/** «Cruising», without what the square adds between brackets for whoever is only visiting */
export const jailName = (board: Board) => loc(board.squares.find((s) => s.type === 'jail')?.name).replace(/\s*\(.*\)$/, '');

export function prizes(stats: GameStats, most = 6): Prize[] {
  const won = PRIZES.flatMap(({ key, icon, least }): Prize[] => {
    const best = Math.max(...stats.players.map((p) => p[key as keyof GameNumbers]), 0);
    const who = stats.players.filter((p) => p[key as keyof GameNumbers] === best);
    return best >= least && who.length === 1 ? [{ key, icon, player: who[0].participant_id, n: best }] : [];
  });
  const picked: Prize[] = [];
  for (let each = 1; picked.length < most && each <= PRIZES.length; each++) {
    for (const p of won) {
      if (picked.length < most && !picked.includes(p) && picked.filter((x) => x.player === p.player).length < each) picked.push(p);
    }
  }
  return picked;
}
