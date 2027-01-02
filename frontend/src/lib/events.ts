import { ptas } from './money';
import { boardVoice, loc, t } from './i18n/index.svelte';
import { wholeGroup } from './groupbuild';
import { cardText } from './boards';
import { CHIP } from './squares';
import { listed } from './trade';
import { deeds, found, idolName, idolOf } from './prayer';
import type { Board, GameEvent, Participant } from './types';

type Side = { cash?: number; squares?: string[]; jail_cards?: number };

/** a card that quotes someone goes inside «»: its own quotes are the inner ones */
const innerQuotes = (s: string) => s.replace(/«/g, '“').replace(/»/g, '”');

/**
 * Turn a stored event (data only) into a sentence in the reader's language, in the past tense and
 * in the second person when it is about the reader ("Pagaste…", "Bea te pagó…").
 */
export function describeEvent(
  ev: GameEvent,
  board: Board,
  participants: Participant[],
  me: string | null = null,
  /** mark squares so <RichText> renders them as square chips */
  chips = false
): string | null {
  const name = (engineId: string | null | undefined) =>
    participants.find((p) => p.engine_id === engineId)?.name ?? '—';
  const sq = (id: string | number | null | undefined) => {
    if (id == null) return '';
    const s = typeof id === 'number' ? board.squares[id] : board.squares.find((x) => x.id === id);
    if (!s) return String(id);
    return chips ? CHIP(s.id) : loc(s.name);
  };
  const d = ev.data;
  const you = me != null && ev.player === me;
  const toYou = me != null && !you && (d.to === me || d.creditor === me);
  /** pick the most specific key that exists: .you, .to_you or the neutral one */
  const say = (key: string, params: Record<string, unknown>) => {
    const variants = you ? [`${key}.you`] : toYou ? [`${key}.to_you`] : [];
    for (const k of variants) {
      const text = t(k, params);
      if (text !== k) return text;
    }
    return t(key, params);
  };
  const p: Record<string, unknown> = { who: name(ev.player), ...d, voice: boardVoice(board) };
  const items = (side: Side) => {
    const parts = [...(side.squares ?? []).map((s) => sq(s))];
    if (side.cash) parts.push(ptas(side.cash));
    if (side.jail_cards) parts.push(t('ev.jail_cards', { n: side.jail_cards, voice: boardVoice(board) }));
    // «A, B y 10 ptas»: the last one is a square only when nothing else comes with them
    const last = side.cash || side.jail_cards ? undefined : loc(board.squares.find((s) => s.id === side.squares?.at(-1))?.name);
    return parts.length ? listed(parts, last) : t('common.nothing');
  };

  switch (ev.kind) {
    case 'dice_rolled':
      return say('ev.dice_rolled', { ...p, d1: d.dice[0], d2: d.dice[1] });
    case 'moved':
      return say('ev.moved', { ...p, sq: sq(d.to) });
    case 'paid':
      return say(`ev.paid.${d.reason}`, { ...p, to: d.to ? name(d.to) : null, sq: sq(d.square) });
    case 'card_drawn': {
      const deck = board.decks[d.deck];
      const card = deck?.cards.find((c) => c.id === d.card);
      return say('ev.card_drawn', { ...p, deckName: loc(deck?.name), text: innerQuotes(loc(cardText(card, ev.seq))) });
    }
    case 'went_to_jail':
      return say(`ev.went_to_jail.${d.reason}`, p);
    case 'repairs': {
      if (!d.amount) return say('ev.repairs.free', p);
      const parts = [
        d.houses ? `${t('ev.repairs.houses', { n: d.houses, voice: p.voice })} × ${ptas(d.per_house)}` : '',
        d.hotels ? `${t('ev.repairs.hotels', { n: d.hotels, voice: p.voice })} × ${ptas(d.per_hotel)}` : ''
      ].filter(Boolean);
      return say('ev.repairs.billed', { ...p, bill: `${parts.join(' + ')} = ${ptas(d.amount)}` });
    }
    case 'left_jail':
      return say(`ev.left_jail.${d.method}`, p);
    case 'jail_encounter':
      return say(`ev.jail_encounter.${d.tip >= 500 ? 'vip' : d.tip >= 200 ? 'big' : d.tip >= 100 ? 'medium' : 'small'}`, p);
    case 'bankrupt':
      // the «Noche de farolas» that ended in a beating
      if (d.streetlights) return say('ev.bankrupt.streetlights', { ...p, to: d.creditor ? name(d.creditor) : null });
      // a payment that could not be covered says why: what was owed and what everything came to
      if (d.owed != null && d.had != null) {
        return say('ev.bankrupt.debt', { ...p, to: d.creditor ? name(d.creditor) : null, owed: d.owed, had: d.had, short: d.owed - d.had });
      }
      return say('ev.bankrupt', { ...p, to: d.creditor ? name(d.creditor) : null });
    case 'game_finished':
      return say(`ev.game_finished.${d.reason}`, { who: name(ev.player) });
    case 'trade_executed':
      return say('ev.trade_executed', {
        who: name(ev.player),
        to: name(d.to),
        give: items({ cash: d.give_cash, squares: d.give_squares, jail_cards: d.give_jail_cards }),
        receive: items({ cash: d.receive_cash, squares: d.receive_squares, jail_cards: d.receive_jail_cards })
      });
    case 'debt_pending':
      return say('ev.debt_pending', { ...p, to: d.to ? name(d.to) : null });
    case 'streetlights_offered':
      return say('ev.streetlights_offered', { ...p, to: d.to ? name(d.to) : null });
    case 'prayer_answered':
      return say(d.at_once ? 'ev.prayer_answered_two' : 'ev.prayer_answered', { ...p, idol: idolName(idolOf(d.idol, boardVoice(board))), to: d.to ? name(d.to) : null, find: found(ev.player ?? '', d.amount ?? 0, you, boardVoice(board)) });
    case 'prayer_offered':
    case 'prayer_declined':
      return say(`ev.${ev.kind}`, { ...p, to: d.to ? name(d.to) : null });
    case 'prayer_unanswered':
      return say(d.at_once ? 'ev.prayer_unanswered_two' : 'ev.prayer_unanswered', { ...p, idol: idolName(idolOf(d.idol, boardVoice(board))), to: d.to ? name(d.to) : null });
    case 'prayer_started':
      return say('ev.prayer_started', { ...p, idol: idolName(idolOf(d.idol, boardVoice(board))), to: d.to ? name(d.to) : null, deeds: deeds(d.questions ?? [], d.answers ?? [], you, boardVoice(board)) });
    case 'streetlights_picked':
      return say(`ev.streetlights_picked.${d.free ? 'free.' : ''}${d.tip >= 2500 ? 'vip' : d.outcome}`,
        { ...p, n: (d.choice ?? 0) + 1, count: (d.mortgaged ?? []).length });
    case 'streetlights_visited':
      return say('ev.streetlights_visited', p);
    case 'can_buy':
    case 'cannot_afford':
    case 'bought':
    case 'declined':
    case 'built':
    case 'building_sold':
    case 'mortgaged':
    case 'unmortgaged':
    case 'rent_waived':
    case 'auction_opened':
    case 'auction_won':
    case 'auction_no_sale':
    case 'square_in_auction':
    case 'drink_used':
      return say(`ev.${ev.kind}`, { ...p, sq: sq(d.square) });
    case 'group_built': {
      const group = loc(board.groups.find((g) => g.id === d.group)?.name);
      const key = wholeGroup(board, d.group, d.squares) ? 'ev.group_built' : 'ev.group_levelled';
      return say(key, { ...p, group, list: d.squares.map((s: string) => sq(s)).join(', ') });
    }
    case 'rule_changed':
      return t(`ev.rule_changed.${d.rule}`);
    case 'game_paused':
      return t('ev.game_paused');
    case 'game_resumed':
      return ev.player ? say('ev.game_resumed', p) : t('ev.game_resumed.admin');
    case 'turn_started':
    case 'game_started':
    case 'passed_go':
    case 'collected':
    case 'stayed_in_jail':
    case 'resigned':
    case 'turn_timed_out':
    case 'mortgage_interest_paid':
    case 'auto_liquidation':
      return say(`ev.${ev.kind}`, p);
    default:
      return t('ev.unknown', { kind: ev.kind });
  }
}

/** Events worth highlighting in the board centre and in "while you were away". */
export const HIGHLIGHT_KINDS = new Set([
  'streetlights_visited', 'jail_encounter', 'drink_used',
  'card_drawn', 'bought', 'paid', 'went_to_jail', 'bankrupt', 'built', 'group_built', 'game_finished', 'auction_won',
  'auction_opened', 'trade_executed', 'turn_timed_out', 'passed_go', 'collected', 'mortgaged', 'resigned',
  'streetlights_offered', 'streetlights_picked', 'prayer_started', 'prayer_answered', 'prayer_unanswered',
  'rule_changed', 'game_paused', 'game_resumed'
]);

/** Noise that is not worth showing in summaries. */
export const QUIET_KINDS = new Set(['can_buy', 'moved', 'turn_started', 'dice_rolled']);
