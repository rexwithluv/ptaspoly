import { describe, expect, it } from 'vitest';
import { LINES, momentLine, momentOf, seasonOf } from './moment';
import { es } from './i18n/es';
import { gl } from './i18n/gl';

describe('the moment of the day', () => {
  it('splits the day in morning, afternoon and night', () => {
    expect(momentOf(new Date(2026, 2, 3, 6, 0))).toBe('morning');
    expect(momentOf(new Date(2026, 2, 3, 12, 59))).toBe('morning');
    expect(momentOf(new Date(2026, 2, 3, 13, 0))).toBe('afternoon');
    expect(momentOf(new Date(2026, 2, 3, 21, 0))).toBe('night');
    expect(momentOf(new Date(2026, 2, 3, 3, 0))).toBe('night');
  });

  it('knows Christmas, San Xoán and the summer', () => {
    expect(seasonOf(new Date(2026, 11, 22))).toBe('xmas');
    expect(seasonOf(new Date(2027, 0, 6))).toBe('xmas');
    expect(seasonOf(new Date(2027, 0, 7))).toBe(null);
    expect(seasonOf(new Date(2026, 5, 23))).toBe('sanxoan');
    expect(seasonOf(new Date(2026, 7, 10))).toBe('summer');
    expect(seasonOf(new Date(2026, 3, 10))).toBe(null);
  });

  it('picks a line of the season, San Xoán only on its night', () => {
    expect(momentLine(new Date(2026, 11, 22, 10))).toMatch(/^home\.line\.xmas\.\d$/);
    expect(momentLine(new Date(2026, 5, 23, 23))).toMatch(/^home\.line\.sanxoan\.\d$/);
    expect(momentLine(new Date(2026, 5, 23, 10))).toMatch(/^home\.line\.morning\.\d$/);
    expect(momentLine(new Date(2026, 3, 10, 16))).toMatch(/^home\.line\.afternoon\.\d$/);
  });

  it('keeps the same line through a moment', () => {
    expect(momentLine(new Date(2026, 3, 10, 14, 5), 'ana')).toBe(momentLine(new Date(2026, 3, 10, 19, 50), 'ana'));
  });

  it('has every line in both languages', () => {
    for (const [set, n] of Object.entries(LINES)) {
      for (let i = 0; i < n; i++) {
        expect(Object.keys(es)).toContain(`home.line.${set}.${i}`);
        expect(Object.keys(gl)).toContain(`home.line.${set}.${i}`);
      }
    }
  });
});
