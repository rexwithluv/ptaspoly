/*
 * The practice game (v3): what to tell somebody the first time each thing happens, how it went at the
 * end, and what this browser remembers of the advice. Pure, but for `memory`; the card is PracticeTip.
 */
import type { Board, Game, GameEvent } from './types';

export const TIPS = {
  debt: 'coins', jail: 'ticket', buy: 'house', auction: 'gavel', trade: 'swap', group: 'star', build: 'house',
  rent: 'coins', mortgage: 'coins', roll: 'dice', deal: 'swap', end: 'next'
} as const;
export type Tip = keyof typeof TIPS;

const LOW_CASH = 200;
const DEALS_FROM = 3; // round: before, hardly anybody has anything to trade

/** The advice for what is on the screen: the most pressing one not seen yet, or none. */
export function tipFor(game: Game, board: Board, events: GameEvent[], seen: ReadonlySet<Tip>): Tip | null {
  const state = game.state;
  const me = game.participants.find((p) => p.is_me)?.engine_id;
  if (!state || !me || game.status !== 'active') return null;
  const mine = game.my_turn;
  const allowed = new Set(game.allowed_actions);
  const owner = (id: string) => state.properties[id]?.owner;
  const groups = board.groups.map((g) => board.squares.filter((s) => s.type === 'street' && s.group === g.id)).filter((g) => g.length);
  const player = state.players.find((p) => p.id === me);

  const now: Record<Tip, () => boolean> = {
    debt: () => mine && state.phase === 'raising_funds',
    jail: () => mine && state.phase === 'in_jail',
    buy: () => mine && allowed.has('buy'),
    auction: () => game.auctions.some((a) => !a.my_bid),
    trade: () => game.trades_pending.incoming > 0,
    group: () => groups.some((g) => g.every((s) => owner(s.id) === me)),
    build: () => groups.some((g) => g.some((s) => owner(s.id) === me && state.properties[s.id].level > 0)),
    rent: () => events.some((e) => e.kind === 'paid' && e.player === me && e.data.reason === 'rent'),
    mortgage: () => mine && (player?.cash ?? 0) < LOW_CASH && Object.values(game.square_actions).some((a) => a.includes('mortgage')),
    roll: () => mine && allowed.has('roll'),
    deal: () => mine && state.round >= DEALS_FROM && groups.some((g) => g.some((s) => owner(s.id) === me) && g.some((s) => owner(s.id) && owner(s.id) !== me)),
    end: () => mine && allowed.has('end_turn')
  };
  return (Object.keys(TIPS) as Tip[]).find((k) => !seen.has(k) && now[k]()) ?? null;
}

export type Outcome = { place: number | null; worth: number };

/** How the game went for you: your place and what you ended up with; no place if you went broke. */
export function outcomeOf(game: Game, events: GameEvent[]): Outcome {
  const me = game.participants.find((p) => p.is_me);
  const worth: Record<string, number> = [...events].reverse().find((e) => e.kind === 'game_finished')?.data.net_worth ?? {};
  const own = me ? worth[me.engine_id] : undefined;
  if (!me || own === undefined) return { place: null, worth: 0 };
  // the winner first, whatever they had, as on the profile
  if (game.winner_participant_id === me.id) return { place: 1, worth: own };
  const above = Object.entries(worth).filter(([k, v]) => k !== me.engine_id && v > own).length;
  return { place: Math.max(2, above + 1), worth: own };
}

/** What this browser remembers: the advice already read in the practice game under way. */
const KEY = 'ptaspoly.practice';
export const memory = {
  read(id: string): { off: boolean; seen: Tip[] } {
    try {
      const m = JSON.parse(localStorage.getItem(KEY) ?? 'null');
      if (m?.id === id) return { off: !!m.off, seen: Array.isArray(m.seen) ? m.seen : [] };
    } catch { /* nothing kept */ }
    return { off: false, seen: [] };
  },
  write(id: string, off: boolean, seen: Iterable<Tip>) {
    try { localStorage.setItem(KEY, JSON.stringify({ id, off, seen: [...seen] })); } catch { /* it will be told again */ }
  }
};
