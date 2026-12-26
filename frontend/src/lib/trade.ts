/*
 * Trades (#183): what can change hands, how to show it, and what a trade does to the colour groups.
 * Pure functions: the board, the game state and the two sides of the offer in, plain data out.
 */
import { i18n, loc, t } from './i18n/index.svelte';
import { ptas } from './money';
import { CHIP } from './squares';
import type { Board, GameState, Group, Square, TradeSide } from './types';

/** Properties `engineId` can trade: theirs, with no buildings anywhere in their colour group. */
export function tradeable(board: Board, state: GameState, engineId: string): Square[] {
  return board.squares.filter((sq) => {
    const prop = state.properties[sq.id];
    if (!prop || prop.owner !== engineId) return false;
    if (!sq.group) return true;
    return board.squares.filter((x) => x.group === sq.group).every((x) => !state.properties[x.id]?.level);
  });
}

export type SquareGroup = { key: string; group: Group | null; kind: 'street' | 'transit' | 'utility'; squares: Square[] };

/** `squares` grouped as on the board: the colour groups in order, then transport, then services. */
export function groupedSquares(board: Board, squares: Square[]): SquareGroup[] {
  const ids = new Set(squares.map((s) => s.id));
  const pick = (f: (s: Square) => boolean) => board.squares.filter((s) => ids.has(s.id) && f(s));
  const out: SquareGroup[] = [];
  for (const group of board.groups) {
    const list = pick((s) => s.group === group.id);
    if (list.length) out.push({ key: group.id, group, kind: 'street', squares: list });
  }
  for (const kind of ['transit', 'utility'] as const) {
    const list = pick((s) => s.type === kind && !s.group);
    if (list.length) out.push({ key: kind, group: null, kind, squares: list });
  }
  return out;
}

export type TradeHint =
  /** after the trade you own the whole group */
  | { kind: 'you_complete'; group: Group }
  /** after the trade the other player owns the whole group */
  | { kind: 'they_complete'; group: Group }
  /** you owned the whole group and would not any more */
  | { kind: 'you_break'; group: Group };

/** What the trade does to the colour groups it touches, for `me` giving `give` to `them` and getting `receive`. */
export function tradeHints(board: Board, state: GameState, me: string, them: string, give: TradeSide, receive: TradeSide): TradeHint[] {
  const before = (id: string) => state.properties[id]?.owner ?? null;
  const after = (id: string) => (give.squares.includes(id) ? them : receive.squares.includes(id) ? me : before(id));
  const touched = new Set(
    [...give.squares, ...receive.squares].map((id) => board.squares.find((s) => s.id === id)?.group).filter((g): g is string => !!g)
  );
  const hints: TradeHint[] = [];
  for (const group of board.groups) {
    if (!touched.has(group.id)) continue;
    const streets = board.squares.filter((s) => s.type === 'street' && s.group === group.id);
    const whole = (who: string, owner: (id: string) => string | null) => streets.length > 0 && streets.every((s) => owner(s.id) === who);
    if (!whole(me, before) && whole(me, after)) hints.push({ kind: 'you_complete', group });
    if (!whole(them, before) && whole(them, after)) hints.push({ kind: 'they_complete', group });
    if (whole(me, before) && !whole(me, after)) hints.push({ kind: 'you_break', group });
  }
  return hints;
}

export type SideChange = { added: string[]; removed: string[]; cash: number; jail_cards: number };

/** What changes in one side of a trade: squares that come in and go out, and how much more (or less) money and cards. */
export function sideChange(before: TradeSide, after: TradeSide): SideChange {
  return {
    added: after.squares.filter((id) => !before.squares.includes(id)),
    removed: before.squares.filter((id) => !after.squares.includes(id)),
    cash: after.cash - before.cash,
    jail_cards: after.jail_cards - before.jail_cards
  };
}
export const isSame = (c: SideChange) => !c.added.length && !c.removed.length && !c.cash && !c.jail_cards;

/** «A, B y C». In Spanish it is «e» before a name that sounds like i («Bouzas e Illa…»), so it needs what the last one is called. */
export function listed(parts: string[], lastName = parts.at(-1) ?? ''): string {
  if (parts.length < 2) return parts[0] ?? '';
  const and = i18n.locale === 'es' && /^h?[ií](?![aeou])/i.test(lastName) ? 'e' : t('trade.and');
  return `${parts.slice(0, -1).join(', ')} ${and} ${parts.at(-1)}`;
}

/** squares as the chips of RichText */
export const chips = (board: Board, ids: string[]) => listed(ids.map(CHIP), loc(board.squares.find((s) => s.id === ids.at(-1))?.name));

/** One side of a trade in words: its squares (as chips), its money and its cards. Empty: ''. */
export function sideText(board: Board, side: TradeSide): string {
  const extra = [side.cash ? ptas(side.cash) : '', side.jail_cards ? t('ev.jail_cards', { n: side.jail_cards }) : ''].filter(Boolean);
  return extra.length ? listed([...side.squares.map(CHIP), ...extra]) : chips(board, side.squares);
}

/**
 * What a counter-offer changes, in a sentence or two for whoever makes it: «Pides también Rúa Tide y
 * 100 ptas menos. Das Praia da Ladeira en vez de Porta do Sol.»
 */
export function changeText(board: Board, ask: SideChange, give: SideChange): string {
  const say = (side: 'ask' | 'give', c: SideChange): string[] => {
    const amount = (n: number, what: string) => t(n > 0 ? 'trade.chg.more' : 'trade.chg.less', { what });
    const sums = [
      c.cash ? amount(c.cash, ptas(Math.abs(c.cash))) : '',
      c.jail_cards ? amount(c.jail_cards, t('ev.jail_cards', { n: Math.abs(c.jail_cards) })) : ''
    ].filter(Boolean);
    const added = chips(board, c.added), removed = chips(board, c.removed);
    if (added && removed) return [t(`trade.chg.${side}.swap`, { added, removed }) + (sums.length ? `, ${t('trade.and')} ${listed(sums)}` : '')];
    if (added) return [t(`trade.chg.${side}.add`, { added: listed([...c.added.map(CHIP), ...sums], sums.at(-1) ?? loc(board.squares.find((s) => s.id === c.added.at(-1))?.name)) })];
    return [
      ...(removed ? [t(`trade.chg.${side}.remove`, { removed })] : []),
      ...(sums.length ? [t(`trade.chg.${side}.sums`, { sums: listed(sums) })] : [])
    ];
  };
  return [...say('ask', ask), ...say('give', give)].map((x) => `${x}.`).join(' ');
}
