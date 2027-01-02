/*
 * The game's history told turn by turn (the newest turn first) and, inside each turn, in the order
 * things happened. What belongs together is one line: the roll and the move (and passing Go), a
 * card and what it did, landing on «go to jail» and going. Each turn says how much its player won
 * or lost and, in somebody else's turn, how much the reader did. Pure: the game page renders it.
 */
import { describeEvent } from './events';
import { boardVoice, t } from './i18n/index.svelte';
import { groupThousands } from './money';
import { CHIP } from './squares';
import type { Board, GameEvent, Participant } from './types';

export type HistoryLine = {
  /** the event that gives the line its icon and its time */
  ev: GameEvent;
  /** every event the line tells (one, or several merged) */
  events: GameEvent[];
  text: string;
  /** a card's money, shown as a tag: +100 / −50 */
  money: number | null;
  mine: boolean;
};
/** what somebody won or lost in a turn, and who it is */
export type TurnBalance = { who: string; me: boolean; n: number };
/** `balances`: whose turn it is and, in somebody else's, also the reader if their money changed */
export type HistoryTurn = { title: string; player: string | null; mine: boolean; balances: TurnBalance[]; lines: HistoryLine[] };

/** How much an event changes `player`'s cash (0 when it does not touch it). */
export function cashDelta(ev: GameEvent, player: string): number {
  const d = ev.data as Record<string, any>;
  const own = ev.player === player;
  switch (ev.kind) {
    case 'jail_encounter': return own ? d.tip ?? 0 : 0;
    case 'passed_go': return own ? d.amount ?? 0 : 0;
    case 'collected': return (own ? d.amount ?? 0 : 0) - (d.from === player ? d.amount ?? 0 : 0);
    case 'paid': return (own ? -(d.amount ?? 0) : 0) + (d.to === player ? d.amount ?? 0 : 0);
    case 'bought':
    case 'auction_won': return own ? -(d.price ?? 0) : 0;
    case 'built':
    case 'group_built': return own ? -(d.cost ?? 0) : 0;
    case 'building_sold': return own ? d.refund ?? 0 : 0;
    case 'mortgaged': return own ? d.amount ?? 0 : 0;
    case 'unmortgaged':
    case 'mortgage_interest_paid': return own ? -(d.amount ?? 0) : 0;
    case 'trade_executed':
      if (own) return (d.receive_cash ?? 0) - (d.give_cash ?? 0);
      if (d.to === player) return (d.give_cash ?? 0) - (d.receive_cash ?? 0);
      return 0;
    case 'bankrupt': return d.creditor === player ? d.cash_transferred ?? 0 : 0;
    default: return 0;
  }
}

const CARD_MONEY = (ev: GameEvent) => (ev.kind === 'collected' || ev.kind === 'paid') && (ev.data as Record<string, any>).reason === 'card';

export function historyTurns(events: GameEvent[], board: Board, participants: Participant[], me: string | null): HistoryTurn[] {
  const voice = boardVoice(board);
  const name = (id: string | null | undefined) => participants.find((p) => p.engine_id === id)?.name ?? '—';
  const say = (ev: GameEvent) => describeEvent(ev, board, participants, me, true);
  const turns: HistoryTurn[] = [];
  let current: HistoryTurn | null = null;
  let events_of_turn: GameEvent[] = [];
  const close = () => {
    if (!current) return;
    const { player } = current;
    const won = (id: string) => events_of_turn.reduce((sum, ev) => sum + cashDelta(ev, id), 0);
    if (player && current.lines.length) {
      current.balances.push({ who: player === me ? t('hist.you') : name(player), me: player === me, n: won(player) });
      const own = me && player !== me ? won(me) : 0;
      if (own) current.balances.push({ who: t('hist.you'), me: true, n: own });
    }
    turns.push(current);
  };

  for (let i = 0; i < events.length; i++) {
    const ev = events[i];
    if (ev.kind === 'turn_started' || ev.kind === 'game_started' || !current) {
      close();
      current = { title: say(ev) ?? '', player: ev.kind === 'turn_started' ? ev.player : null, mine: me != null && ev.kind === 'turn_started' && ev.player === me, balances: [], lines: [] };
      events_of_turn = [];
      // the start of a turn (or of the game) is the heading, not a line under it
      if (ev.kind === 'turn_started' || ev.kind === 'game_started') continue;
    }
    events_of_turn.push(ev);
    if (ev.kind === 'can_buy') continue;
    const mine = (e: GameEvent) => e.player === me || (e.data as Record<string, any>).to === me;
    const you = me != null && ev.player === me;
    const d = ev.data as Record<string, any>;

    // the roll, the move it causes and passing Go: one sentence
    const next = events[i + 1];
    if (ev.kind === 'dice_rolled' && next?.kind === 'moved' && next.player === ev.player && (next.data as Record<string, any>).steps != null) {
      const merged = [ev, next];
      let j = i + 2;
      let go = '';
      if (events[j]?.kind === 'passed_go' && events[j].player === ev.player) {
        go = t(you ? 'hist.go.you' : 'hist.go', { amount: groupThousands((events[j].data as Record<string, any>).amount ?? 0), voice });
        merged.push(events[j]);
        j++;
      }
      let text = t(you ? 'hist.roll_move.you' : 'hist.roll_move', {
        who: name(ev.player), d1: d.dice[0], d2: d.dice[1], doubles: d.doubles, go, sq: CHIP(board.squares[(next.data as Record<string, any>).to]?.id ?? ''), voice
      });
      let main = ev;
      // landing on «go to jail»: the same line says where you went
      if (events[j]?.kind === 'went_to_jail' && events[j].player === ev.player && (events[j].data as Record<string, any>).reason === 'square') {
        text += ' ' + (say(events[j]) ?? '');
        main = events[j];
        merged.push(events[j]);
        j++;
      }
      for (const e of merged.slice(1)) events_of_turn.push(e);
      current.lines.push({ ev: main, events: merged, text, money: null, mine: merged.some(mine) });
      i = j - 1;
      continue;
    }

    // a card and what it did: one line, its money as a tag
    if (ev.kind === 'card_drawn') {
      const merged = [ev];
      let text = say(ev) ?? '';
      let money = 0;
      let hasMoney = false;
      let j = i + 1;
      for (; j < events.length; j++) {
        const e = events[j];
        if (CARD_MONEY(e)) { money += cashDelta(e, ev.player ?? ''); hasMoney = true; merged.push(e); continue; }
        if (e.kind === 'repairs' && e.player === ev.player) { text += ' ' + (say(e) ?? ''); merged.push(e); continue; }
        if (e.player === ev.player && (e.kind === 'moved' || e.kind === 'passed_go' || (e.kind === 'went_to_jail' && (e.data as Record<string, any>).reason === 'card'))) {
          text += ' ' + (say(e) ?? '');
          merged.push(e);
          continue;
        }
        break;
      }
      for (const e of merged.slice(1)) events_of_turn.push(e);
      current.lines.push({ ev, events: merged, text, money: hasMoney ? money : null, mine: merged.some(mine) });
      i = j - 1;
      continue;
    }

    const text = say(ev);
    if (text) current.lines.push({ ev, events: [ev], text, money: null, mine: mine(ev) });
  }
  close();
  return turns.reverse();
}
