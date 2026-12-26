import { describe, expect, it } from 'vitest';
import { spaceRolls } from './space';

const press = (over = {}) => ({ code: 'Space', repeat: false, defaultPrevented: false, isComposing: false, ctrlKey: false, altKey: false, metaKey: false, shiftKey: false, ...over });
/** an element that is, or is inside, what matches one of these */
const at = (...is: string[]) => ({ closest: (s: string) => (is.some((x) => s.split(', ').includes(x)) ? ({} as Element) : null) });

describe('the space bar rolls the dice', () => {
  it('with nothing focused, or on a button clicked with the mouse', () => {
    expect(spaceRolls(press(), null, false)).toBe(true);
    expect(spaceRolls(press(), at('body'), false)).toBe(true);
    expect(spaceRolls(press(), at('button'), true)).toBe(true);
  });
  it('but not on a button reached with the keyboard, nor while writing, on a box or inside something open', () => {
    expect(spaceRolls(press(), at('button'), false)).toBe(false);
    for (const x of ['input', 'textarea', 'select', '[contenteditable]', '[role="dialog"]', '[role="menu"]', '[aria-expanded="true"]']) expect(spaceRolls(press(), at(x), true), x).toBe(false);
  });
  it('one press, one roll, and no other key or combination', () => {
    expect(spaceRolls(press({ repeat: true }), null, true)).toBe(false);
    expect(spaceRolls(press({ code: 'Enter' }), null, true)).toBe(false);
    expect(spaceRolls(press({ ctrlKey: true }), null, true)).toBe(false);
    expect(spaceRolls(press({ defaultPrevented: true }), null, true)).toBe(false);
  });
});
