import { beforeEach, describe, expect, it, vi } from 'vitest';
import { keepUnsent, stillThere, unsent } from './unsent';

beforeEach(() => {
  const kept = new Map<string, string>();
  vi.stubGlobal('sessionStorage', { getItem: (k: string) => kept.get(k) ?? null, setItem: (k: string, v: string) => kept.set(k, v), removeItem: (k: string) => kept.delete(k) });
});

describe('what is not sent yet', () => {
  it('is kept for each game until it is sent or cancelled', () => {
    keepUnsent('message', 'a', 'Ola');
    expect(unsent('message', 'a')).toBe('Ola');
    expect(unsent('message', 'b')).toBeNull();
    keepUnsent('message', 'a', null);
    expect(unsent('message', 'a')).toBeNull();
  });
  it('comes back without what its owner no longer has', () => {
    const side = { squares: ['one', 'two'], cash: 300, jail_cards: 1 };
    expect(stillThere(side, { squares: ['two', 'three'], cash: 120, jail_cards: 0 })).toEqual({ squares: ['two'], cash: 120, jail_cards: 0 });
    expect(stillThere(side, { squares: ['one', 'two'], cash: -50, jail_cards: 1 })).toEqual({ squares: ['one', 'two'], cash: 0, jail_cards: 1 });
  });
});
