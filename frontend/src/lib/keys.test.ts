import { describe, expect, it } from 'vitest';
import { gameKey, pressFor, withKey } from './keys';

const press = (key: string, over = {}) => ({ key, repeat: false, defaultPrevented: false, isComposing: false, ctrlKey: false, altKey: false, metaKey: false, shiftKey: false, ...over });
/** an element that is, or is inside, what matches one of these */
const at = (...is: string[]) => ({ closest: (s: string) => (is.some((x) => s.split(', ').includes(x)) ? ({} as Element) : null) });

describe('the keys of the game', () => {
  it('space: with nothing focused, or on a button clicked with the mouse', () => {
    expect(gameKey(press(' '), null, false)).toBe('Space');
    expect(gameKey(press(' '), at('body'), false)).toBe('Space');
    expect(gameKey(press(' '), at('button'), true)).toBe('Space');
    expect(gameKey(press(' '), at('button'), false)).toBe(null);
  });
  it('Enter never takes the place of a button with the focus: it could end the turn', () => {
    expect(gameKey(press('Enter'), null, true)).toBe('Enter');
    expect(gameKey(press('Enter'), at('button'), true)).toBe(null);
  });
  it('numbers and letters work on a button too, in capitals or not', () => {
    expect(gameKey(press('1'), at('button'), false)).toBe('1');
    expect(gameKey(press('b'), null, false)).toBe('B');
    expect(gameKey(press('B'), null, false)).toBe('B');
  });
  it('none while writing, on a box or inside something open', () => {
    for (const key of [' ', 'Enter', '1', 'b'])
      for (const x of ['input', 'textarea', 'select', '[contenteditable]', '[role="dialog"]', '[role="menu"]', '[aria-expanded="true"]']) expect(gameKey(press(key), at(x), true), `${key} ${x}`).toBe(null);
  });
  it('one press, one move, and no other key or combination', () => {
    for (const over of [{ repeat: true }, { ctrlKey: true }, { metaKey: true }, { altKey: true }, { shiftKey: true }, { defaultPrevented: true }, { isComposing: true }]) expect(gameKey(press('1', over), null, true)).toBe(null);
    for (const key of ['Tab', 'Escape', 'ArrowUp', 'F1', 'ñ', '"']) expect(gameKey(press(key), null, true), key).toBe(null);
  });
  it('what a key opens knows it', () => {
    let seen = false;
    pressFor({ click: () => { seen = withKey(); } } as unknown as HTMLElement);
    expect([seen, withKey()]).toEqual([true, false]);
  });
});
