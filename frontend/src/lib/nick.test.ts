import { describe, expect, it } from 'vitest';
import { NICK_RE, nickFormatProblem, normalizeNick } from './nick';

describe('@nick form', () => {
  it('saves what the server would', () => {
    expect(normalizeNick('  @Ana_GZ ')).toBe('ana_gz');
    expect(normalizeNick('@@bea')).toBe('bea');
  });
  it('explains what is wrong', () => {
    expect(nickFormatProblem('an')).toBe('short');
    expect(nickFormatProblem('a'.repeat(21))).toBe('long');
    expect(nickFormatProblem('ana maría')).toBe('chars');
    expect(nickFormatProblem('maría')).toBe('chars');
    expect(nickFormatProblem('ana_22')).toBeNull();
  });
  it('matches the server rule', () => {
    for (const ok of ['ana', 'ana_22', 'x'.repeat(20)]) expect(NICK_RE.test(ok)).toBe(true);
    for (const bad of ['an', 'Ana', 'ana-b', 'x'.repeat(21)]) expect(NICK_RE.test(bad)).toBe(false);
  });
});
