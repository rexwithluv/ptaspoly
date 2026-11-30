import { describe, expect, it } from 'vitest';
import { describeAgent } from './device';

describe('describeAgent', () => {
  it.each([
    ['Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1', 'Safari en iPhone'],
    ['Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/120.0 Mobile Safari/537.36', 'Chrome en Android'],
    ['Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36 Edg/120.0', 'Edge en Windows'],
    ['Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0; rv:121.0) Gecko/20100101 Firefox/121.0', 'Firefox en Mac'],
    ['Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36', 'Chrome en Linux']
  ])('%s', (ua, expected) => {
    expect(describeAgent(ua)).toBe(expected);
  });
  it('unknown or missing', () => {
    expect(describeAgent(null)).toBe('Dispositivo desconocido');
    expect(describeAgent('curl/8.0')).toBe('Dispositivo desconocido');
  });
});
