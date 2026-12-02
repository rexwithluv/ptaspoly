import { describe, expect, it } from 'vitest';
import { unmortgageCost } from './squares';

describe('getting a mortgage back', () => {
  // the same numbers as ptaspoly_engine.building.unmortgage_cost: half the price + 10 %, rounded up
  it('mortgage value plus the interest, rounded up', () => {
    expect(unmortgageCost({ price: 270 }, { unmortgage_interest_pct: 10 })).toBe(149);
    expect(unmortgageCost({ price: 190 }, { unmortgage_interest_pct: 10 })).toBe(105);
    expect(unmortgageCost({ price: 210 }, {})).toBe(116);
    expect(unmortgageCost({ price: 200 }, { unmortgage_interest_pct: 0 })).toBe(100);
  });
});
