import { beforeAll, describe, expect, it, vi } from 'vitest';
import { formatDuration, setLocale, timeLeft } from './index.svelte';

// #164: in the last minute the seconds show, and a passed deadline says so instead of «0 min»
describe('time left', () => {
  // setLocale sets <html lang>; vitest runs without a DOM
  beforeAll(() => vi.stubGlobal('document', { documentElement: {} }));
  const S = 1000, M = 60 * S, H = 60 * M;
  it('counts down the seconds in the last minute', () => {
    setLocale('es');
    expect(formatDuration(59 * S)).toBe('59 s');
    expect(formatDuration(1500)).toBe('2 s');
    expect(formatDuration(60 * S)).toBe('1 min');
    expect(formatDuration(H + 5 * M)).toBe('1 h 5 min');
    expect(formatDuration(26 * H)).toBe('1 d 2 h');
  });
  it('says the time is up once the deadline has passed', () => {
    setLocale('es');
    expect(formatDuration(0)).toBe('Se acabó el tiempo');
    expect(formatDuration(-5 * S)).toBe('Se acabó el tiempo');
    expect(timeLeft(-1)).toBe('Se acabó el tiempo');
    setLocale('gl');
    expect(formatDuration(0)).toBe('Acabou o tempo');
    setLocale('es');
  });
  it('lists, refreshed once a minute, never show stale seconds', () => {
    setLocale('es');
    expect(timeLeft(42 * S)).toBe('Quedan < 1 min');
    expect(timeLeft(12 * M)).toBe('Quedan 12 min');
  });
});
