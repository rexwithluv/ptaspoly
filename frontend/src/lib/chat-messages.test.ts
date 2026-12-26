import { describe, expect, it } from 'vitest';
import { newestOnly, withLoaded, withSent } from './chat-messages';
import type { WallMessage } from './types';

const msg = (id: number, more: Partial<WallMessage> = {}): WallMessage =>
  ({ id, author: 1, text: `m${id}`, deleted: false, mine: false, created_at: '2026-12-26T10:00:00Z', ...more });
const ids = (list: WallMessage[]) => list.map((m) => m.id);

describe('the messages of a chat', () => {
  it('adds what you send at the end', () => {
    expect(ids(withSent([msg(1)], msg(2, { mine: true })))).toEqual([1, 2]);
  });
  it('a message a reload brought already is not repeated', () => {
    const shown = [msg(1), msg(2, { mine: true, deleted: true, text: null })];
    expect(withSent(shown, msg(2, { mine: true }))).toBe(shown); // and what the reload knew of it stays
  });
  it('keeps the order when someone else wrote meanwhile', () => {
    expect(ids(withSent([msg(1), msg(3)], msg(2, { mine: true })))).toEqual([1, 2, 3]);
  });
  it('a list asked for before you sent does not take yours away', () => {
    expect(ids(withLoaded([msg(1), msg(2, { mine: true })], [msg(1)]))).toEqual([1, 2]);
    expect(ids(withLoaded([msg(1, { mine: true })], []))).toEqual([1]);
  });
  it('the list as loaded wins: a deleted message, and the ones of someone you blocked', () => {
    expect(withLoaded([msg(1, { mine: true })], [msg(1, { mine: true, deleted: true, text: null })])[0].deleted).toBe(true);
    expect(ids(withLoaded([msg(1), msg(2, { author: 2 })], [msg(1)]))).toEqual([1]);
  });
  it('an old load that arrives late is left out, and one that failed holds nobody back', () => {
    const ask = newestOnly();
    const first = ask(), second = ask(), failed = ask();
    void failed;
    expect(second()).toBe(true);
    expect(first()).toBe(false);
    expect(ask()()).toBe(true);
  });
});
