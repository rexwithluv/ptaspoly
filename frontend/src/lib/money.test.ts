import { describe, expect, it } from 'vitest';
import { groupThousands, ptas } from './money';

describe('money', () => {
  it('always writes ptas, with a dot for thousands (also four digits)', () => {
    expect(ptas(1500)).toBe('1.500 ptas');
    expect(ptas(50)).toBe('50 ptas');
    expect(ptas(1234567)).toBe('1.234.567 ptas');
    expect(ptas(0)).toBe('0 ptas');
  });
  it('negative amounts use a real minus sign', () => {
    expect(groupThousands(-2500)).toBe('−2.500');
  });
  it('bad input never prints NaN', () => {
    expect(ptas(undefined)).toBe('0 ptas');
    expect(ptas('abc')).toBe('0 ptas');
    expect(ptas('200')).toBe('200 ptas');
  });
});
