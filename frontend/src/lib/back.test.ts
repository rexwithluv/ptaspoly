import { describe, expect, it } from 'vitest';
import { adminBack, backFrom } from './back';

describe('backFrom', () => {
  it('goes from the screens about games to the list of games', () => {
    expect(backFrom('/games/new', true)).toEqual({ path: '/games', label: 'nav.games' });
    expect(backFrom('/games/public', true).path).toBe('/games');
  });
  it('goes from a board to the new game, with that board chosen', () => {
    expect(backFrom('/boards/usc', true)).toEqual({ path: '/games/new?board=usc', label: 'new.title' });
  });
  it('goes from a friend to the friends, and from the form of your profile to your profile', () => {
    expect(backFrom('/friends/7', true)).toEqual({ path: '/friends', label: 'nav.friends' });
    expect(backFrom('/friends/7/numbers', true)).toEqual({ path: '/friends/7', label: 'nav.their_profile' });
    expect(backFrom('/profile/numbers', true)).toEqual({ path: '/profile', label: 'nav.profile' });
    expect(backFrom('/profile/edit', true)).toEqual({ path: '/profile', label: 'nav.profile' });
  });
  it('goes home from everything else', () => {
    for (const p of ['/settings', '/profile', '/help', '/news', '/privacy', '/admin']) expect(backFrom(p, true)).toEqual({ path: '/', label: 'nav.home' });
  });
  it('goes to the front page without a session, and to the sign-in page from the password screens', () => {
    for (const p of ['/join', '/help', '/privacy']) expect(backFrom(p, false)).toEqual({ path: '/', label: 'nav.home' });
    for (const p of ['/forgot', '/reset']) expect(backFrom(p, false)).toEqual({ path: '/login', label: 'auth.login' });
  });
});

describe('adminBack', () => {
  it('goes back to the list the administration came from, never to anything else', () => {
    expect(adminBack('finished')).toBe('/admin?tab=games&filter=finished');
    expect(adminBack('reports')).toBe('/admin?tab=reports');
    for (const v of ['', null, 'x&tab=users', '//evil.example']) expect(adminBack(v)).toBe('/admin?tab=games');
  });
});
