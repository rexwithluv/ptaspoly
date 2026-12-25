import { describe, expect, it } from 'vitest';
import { houseRules, ruleLines, ruleParams } from './rules';
import { t } from './i18n/index.svelte';
import type { GameState } from './types';

const base: GameState['rules'] = { starting_cash: 1500, salary: 200, jail_fine: 50, max_jail_attempts: 3, max_rounds: null, unmortgage_interest_pct: 10 };

describe('«Reglas de esta partida»', () => {
  it('the usual game: clock, money, auctions and managing off turn', () => {
    expect(ruleLines(base, 1440).map((l) => l.key)).toEqual(['rules.turn_days', 'rules.cash', 'rules.auctions', 'rules.off_turn']);
  });
  it('the turn time reads in days, hours or minutes', () => {
    expect(ruleLines(base, 2880)[0]).toMatchObject({ key: 'rules.turn_days', params: { n: 2 } });
    expect(ruleLines(base, 360)[0]).toMatchObject({ key: 'rules.turn_hours', params: { n: 6 } });
    expect(ruleLines(base, 90)[0]).toMatchObject({ key: 'rules.turn_minutes', params: { n: 90 } });
  });
  it('the optional rules show only when they are on', () => {
    const keys = ruleLines({ ...base, auction_mode: 'off', off_turn_management: false, limited_buildings: true, house_supply: 20, hotel_supply: 8, streetlights: true, divine_pardon: true, two_sided_trades: true, max_rounds: 30 }, 60)
      .map((l) => l.key);
    expect(keys).toEqual(['rules.turn_hours', 'rules.cash', 'rules.no_auctions', 'rules.limited', 'rules.streetlights', 'rules.divine_pardon', 'rules.two_sided', 'rules.max_rounds']);
  });
  it('every line has its title and its explanation', () => {
    const all = ruleLines({ ...base, limited_buildings: true, streetlights: true, max_rounds: 30 }, 1440)
      .concat(ruleLines({ ...base, auction_mode: 'off' }, 90), ruleLines(base, 60));
    for (const l of all) {
      expect(t(l.key, l.params)).not.toBe(l.key);
      expect(t(`${l.key}_help`, l.params)).not.toBe(`${l.key}_help`);
    }
  });
  it('the waiting room lists what makes the game its own, not what almost every game has', () => {
    expect(houseRules({ ...base, two_sided_trades: true, streetlights: true, max_rounds: 30 }, 1440).map((l) => l.key))
      .toEqual(['rules.auctions', 'rules.streetlights', 'rules.max_rounds']);
    expect(ruleParams({ cash: 1500, n: 2000 })).toEqual({ cash: '1.500', n: 2000 });
  });
});
