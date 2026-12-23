import { groupThousands } from './money';
import type { GameState } from './types';

/** One line of «Reglas de esta partida»: an icon, what the rule is and, in a few words, what it means. */
export type RuleLine = { icon: string; key: string; params?: Record<string, number> };

/**
 * The rules of one game, in the order a newcomer needs them: the clock, the money, and then the
 * optional rules that make this game different. The usual ones (jail, rent, houses) stay in the manual.
 */
export function ruleLines(rules: GameState['rules'], turnMinutes: number): RuleLine[] {
  const m = Math.max(1, Math.round(turnMinutes));
  const turn: RuleLine = m % 1440 === 0 ? { icon: 'clock', key: 'rules.turn_days', params: { n: m / 1440 } }
    : m % 60 === 0 ? { icon: 'clock', key: 'rules.turn_hours', params: { n: m / 60 } }
    : { icon: 'clock', key: 'rules.turn_minutes', params: { n: m } };
  const lines: RuleLine[] = [turn, { icon: 'coins', key: 'rules.cash', params: { cash: rules.starting_cash, salary: rules.salary } }];
  lines.push(rules.auction_mode === 'off' ? { icon: 'gavel', key: 'rules.no_auctions' } : { icon: 'gavel', key: 'rules.auctions' });
  if (rules.limited_buildings) lines.push({ icon: 'house', key: 'rules.limited', params: { houses: rules.house_supply ?? 32, hotels: rules.hotel_supply ?? 12 } });
  if (rules.off_turn_management !== false) lines.push({ icon: 'swap', key: 'rules.off_turn' });
  if (rules.streetlights) lines.push({ icon: 'night', key: rules.streetlights_anytime ? 'rules.streetlights_anytime' : 'rules.streetlights' });
  if (rules.divine_pardon) lines.push({ icon: 'pray', key: rules.prayer_at_once_for_two ? 'rules.divine_pardon_two' : 'rules.divine_pardon' });
  if (rules.two_sided_trades) lines.push({ icon: 'swap', key: 'rules.two_sided' });
  if (rules.max_rounds) lines.push({ icon: 'trophy', key: 'rules.max_rounds', params: { n: rules.max_rounds } });
  return lines;
}

/** What makes this game its own, for a short list: not the clock and the money (they go apart) nor what almost every game has. */
export const houseRules = (rules: GameState['rules'], turnMinutes: number) =>
  ruleLines(rules, turnMinutes).slice(2).filter((l) => l.key !== 'rules.off_turn' && l.key !== 'rules.two_sided');

/** the figures of a rule as its text wants them: money with its thousands, counts as they are */
export const ruleParams = (params?: Record<string, number>) =>
  Object.fromEntries(Object.entries(params ?? {}).map(([k, v]) => [k, k === 'n' ? v : groupThousands(v)]));
