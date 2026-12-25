import { describe, expect, it } from 'vitest';
import { nextOf, placeOf, withNext } from './next';

const at = (next: string, base = '') => nextOf(new URL(`https://ptas.gal${base}/login?next=${encodeURIComponent(next)}`), base);

describe('where they were going', () => {
  it('keeps the rooms, the friend links and everything else of the app', () => {
    expect(at('/games/abc')).toBe('/games/abc');
    expect(at('/friends?code=ABCD1234')).toBe('/friends?code=ABCD1234');
    expect(at('/invite/ABCD')).toBe('/invite/ABCD');
    expect(at('/ptas/games/abc', '/ptas')).toBe('/ptas/games/abc');
  });
  it('never leaves the app', () => {
    for (const bad of ['//otra.web', '/\\otra.web', '/\\/otra.web', '/\t/otra.web', 'https://otra.web/', 'javascript:alert(1)', 'otra.web', '/x/..//otra.web', '']) expect(at(bad), bad).toBeNull();
    expect(at('/games/abc', '/ptas')).toBeNull();
  });
  it('does not go round in circles, and home needs no saying', () => {
    for (const door of ['/', '/login', '/register?next=/games', '/welcome', '/reset?token=x']) expect(at(door), door).toBeNull();
  });
  it('travels from door to door', () => {
    const next = nextOf(new URL(`https://ptas.gal${withNext('/register', '/friends?code=A&x=1')}`), '');
    expect(next).toBe('/friends?code=A&x=1');
    expect(withNext('/login', null)).toBe('/login');
  });
  it('knows what waits there', () => {
    expect(placeOf('/games/abc', '')).toBe('game');
    expect(placeOf('/ptas/invite/ABCD', '/ptas')).toBe('game');
    expect(placeOf('/friends?code=ABCD', '')).toBe('friend');
    for (const other of ['/games', '/games/new', '/games/public', '/friends', '/profile', null]) expect(placeOf(other, ''), `${other}`).toBeNull();
  });
});
