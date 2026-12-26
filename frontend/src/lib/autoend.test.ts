import { describe, expect, it } from 'vitest';
import { nothingLeft, takesOver } from './autoend';

const calm = { phase: 'manage', extra_roll: false, debt: null, pending_buy: null } as unknown as Parameters<typeof nothingLeft>[0];
const can = (...a: string[]) => new Set(a);

describe('ending the turn by itself', () => {
  it('comes whenever nothing is left to decide, whatever you did last', () => {
    expect(nothingLeft(calm, can('end_turn'))).toBe(true);
    expect(nothingLeft(calm, can('end_turn', 'build', 'go_streetlights'))).toBe(true);
  });
  it('waits for a purchase, a debt, another throw or somebody else', () => {
    for (const more of [{ pending_buy: 's03' }, { debt: { amount: 10 } }, { extra_roll: true }, { phase: 'raising_funds' }]) {
      expect(nothingLeft({ ...calm, ...more } as typeof calm, can('end_turn'))).toBe(false);
    }
    expect(nothingLeft(calm, can('roll', 'end_turn'))).toBe(false);
    expect(nothingLeft(calm, can())).toBe(false);
  });
  it('leaves the turn to you once you are running your properties', () => {
    for (const a of ['build', 'build_group', 'sell_building', 'mortgage', 'unmortgage']) expect(takesOver(a, calm)).toBe(true);
    for (const a of ['roll', 'buy', 'decline', 'pay_debt', 'go_streetlights']) expect(takesOver(a, calm)).toBe(false);
    expect(takesOver('mortgage', { phase: 'raising_funds' } as typeof calm)).toBe(false); // to pay a debt
  });
});
