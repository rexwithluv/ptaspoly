import { ptas } from './money';
import { describeEvent } from './events';
import { boardVoice, loc, t } from './i18n/index.svelte';
import { CHIP } from './squares';
import type { Board, GameEvent, Participant } from './types';

/*
 * Narrator mode (issue #57, off by default): the big moments of the game told like a match
 * commentator, with a few variants per moment so it does not repeat itself. Anything without a
 * line of its own falls back to the plain history sentence.
 */
export function narrate(ev: GameEvent, board: Board, participants: Participant[], me: string | null, chips = false): string | null {
  const name = (id: string | null | undefined) => participants.find((p) => p.engine_id === id)?.name ?? '—';
  const sq = (id: string | null | undefined) => {
    const s = id == null ? null : board.squares.find((x) => x.id === id);
    if (!s) return '';
    return chips ? CHIP(s.id) : loc(s.name);
  };
  const d = ev.data as Record<string, any>;
  const p = { who: name(ev.player), to: name(d.to ?? d.creditor), sq: sq(d.square), pick: Math.abs(ev.seq ?? 0), money: ptas(d.amount ?? d.price ?? 0), voice: boardVoice(board) };
  let key: string | null = null;
  switch (ev.kind) {
    case 'dice_rolled': key = d.doubles ? 'narr.doubles' : null; break;
    case 'bought': key = 'narr.bought'; break;
    case 'paid': key = d.reason === 'rent' ? ((d.amount ?? 0) >= 200 ? 'narr.rent_big' : 'narr.rent') : d.reason === 'tax' ? 'narr.tax' : null; break;
    case 'went_to_jail': key = 'narr.jail'; break;
    case 'left_jail': key = 'narr.out_of_jail'; break;
    case 'passed_go': key = 'narr.go'; break;
    case 'built': key = d.level === 5 ? 'narr.hotel' : 'narr.built'; break;
    case 'mortgaged': key = d.forced ? 'narr.mortgaged_forced' : null; break;
    case 'bankrupt': key = d.streetlights ? 'narr.hospital' : 'narr.bankrupt'; break;
    case 'streetlights_offered': key = 'narr.streetlights'; break;
    case 'auction_won': key = 'narr.auction_won'; break;
    case 'trade_executed': key = 'narr.trade'; break;
    case 'game_finished': key = 'narr.finished'; break;
    case 'turn_timed_out': key = 'narr.timeout'; break;
  }
  if (key) {
    const text = t(key, p);
    if (text !== key) return text;
  }
  return describeEvent(ev, board, participants, me, chips);
}
