import { describe, expect, it } from 'vitest';
import { easter, isReis, seasonOf } from './season';

const on = (y: number, m: number, d: number, h = 12) => seasonOf(new Date(y, m - 1, d, h));

describe('the holiday of each date', () => {
  it('Nadal goes over New Year and ends with the Three Kings, at midnight', () => {
    expect([on(2026, 12, 7, 23), on(2026, 12, 8, 0), on(2026, 12, 31, 23), on(2027, 1, 1, 0), on(2027, 1, 6, 23), on(2027, 1, 7, 0)])
      .toEqual([null, 'nadal', 'nadal', 'nadal', 'nadal', null]);
    expect([isReis(new Date(2027, 0, 5)), isReis(new Date(2027, 0, 4))]).toEqual([true, false]);
  });
  it('Entroido moves with Easter', () => {
    const iso = (y: number) => new Date(easter(y)).toISOString().slice(0, 10);
    expect([2024, 2025, 2026, 2027, 2038].map(iso)).toEqual(['2024-03-31', '2025-04-20', '2026-04-05', '2027-03-28', '2038-04-25']);
    // Shrove Tuesday: 17 February 2026 and 9 February 2027
    expect([on(2026, 2, 11), on(2026, 2, 12), on(2026, 2, 17), on(2026, 2, 18), on(2026, 2, 19)]).toEqual([null, 'entroido', 'entroido', 'entroido', null]);
    expect(on(2027, 2, 9)).toBe('entroido');
  });
  it('San Xoán, Orgullo and Samaín', () => {
    expect([on(2027, 6, 22), on(2027, 6, 23), on(2027, 6, 24), on(2027, 6, 25), on(2027, 6, 30), on(2027, 7, 1)]).toEqual([null, 'sanxoan', 'sanxoan', 'orgullo', 'orgullo', null]);
    expect([on(2027, 10, 28), on(2027, 10, 31), on(2027, 11, 2), on(2027, 11, 3), on(2027, 9, 15)]).toEqual([null, 'samain', 'samain', null, null]);
  });
});
