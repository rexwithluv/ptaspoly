import { loc, t } from './i18n/index.svelte';
import type { Board, GameEvent, Participant } from './types';

/** Turn a stored event (data only) into a sentence in the reader's language. */
export function describeEvent(ev: GameEvent, board: Board, participants: Participant[]): string | null {
  const name = (engineId: string | null | undefined) =>
    participants.find((p) => p.engine_id === engineId)?.name ?? '—';
  const sq = (id: string | null | undefined) => {
    if (id == null) return '';
    const s = typeof id === 'number' ? board.squares[id] : board.squares.find((x) => x.id === id);
    return s ? loc(s.name) : String(id);
  };
  const d = ev.data;
  const p: Record<string, unknown> = { who: name(ev.player), ...d };
  switch (ev.kind) {
    case 'dice_rolled':
      return t('ev.dice_rolled', { ...p, d1: d.dice[0], d2: d.dice[1] });
    case 'moved':
      return t('ev.moved', { ...p, sq: sq(d.to) });
    case 'paid': {
      const key = `ev.paid.${d.reason}`;
      return t(key, { ...p, to: d.to ? name(d.to) : null, sq: sq(d.square) });
    }
    case 'card_drawn': {
      const deck = board.decks[d.deck];
      const card = deck?.cards.find((c) => c.id === d.card);
      return t('ev.card_drawn', { ...p, deckName: loc(deck?.name), text: loc(card?.text) });
    }
    case 'went_to_jail':
      return t(`ev.went_to_jail.${d.reason}`, p);
    case 'left_jail':
      return t(`ev.left_jail.${d.method}`, p);
    case 'bankrupt':
      return t('ev.bankrupt', { ...p, to: d.creditor ? name(d.creditor) : null });
    case 'game_finished':
      return t(`ev.game_finished.${d.reason}`, { who: name(ev.player) });
    case 'can_buy':
    case 'cannot_afford':
    case 'bought':
    case 'declined':
    case 'built':
    case 'building_sold':
    case 'mortgaged':
    case 'unmortgaged':
    case 'rent_waived':
      return t(`ev.${ev.kind}`, { ...p, sq: sq(d.square) });
    case 'turn_started':
    case 'game_started':
    case 'passed_go':
    case 'collected':
    case 'stayed_in_jail':
    case 'resigned':
    case 'turn_timed_out':
      return t(`ev.${ev.kind}`, p);
    default:
      return t('ev.unknown', { kind: ev.kind });
  }
}

/** Events worth highlighting in the board centre. */
export const HIGHLIGHT_KINDS = new Set(['card_drawn', 'bought', 'paid', 'went_to_jail', 'bankrupt', 'built', 'game_finished']);
