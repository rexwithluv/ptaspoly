/*
 * The space bar rolls the dice, for whoever plays with a keyboard. It gives way to everything else space
 * already does: writing, ticking a box, or pressing the button you have reached with the keyboard.
 */
const WRITING = 'input, textarea, select, [contenteditable]';
const PRESSED = 'button, a[href], [role="button"], [role="tab"], [tabindex="0"]';
const OPEN = '[role="dialog"], [role="alertdialog"], [role="menu"], [role="listbox"], [aria-expanded="true"], summary';

type Key = Pick<KeyboardEvent, 'code' | 'repeat' | 'defaultPrevented' | 'ctrlKey' | 'altKey' | 'metaKey' | 'shiftKey' | 'isComposing'>;

/** Is this press for the dice? `at` is what has the focus; `mouse`, whether it got there with the mouse: a button you
 * have clicked keeps the focus, but nobody sees it there. (The browser cannot say: any key turns :focus-visible on.) */
export function spaceRolls(e: Key, at: Pick<Element, 'closest'> | null, mouse: boolean): boolean {
  if (e.code !== 'Space' || e.repeat || e.defaultPrevented || e.isComposing || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return false;
  if (!at) return true;
  return !at.closest(WRITING) && !at.closest(OPEN) && (mouse || !at.closest(PRESSED));
}
