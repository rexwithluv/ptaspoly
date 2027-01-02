/*
 * Playing a turn with the keyboard (#446). Each button says its own key in `aria-keyshortcuts`, and the game
 * screen presses the one that has the key you hit, so what is drawn and what it does never differ.
 * Space goes on (roll, close a card), numbers choose, Enter confirms and letters are an initial.
 * A key gives way to everything it already does: writing, ticking a box, or a button reached with the keyboard.
 */
const WRITING = 'input, textarea, select, [contenteditable]';
const PRESSED = 'button, a[href], [role="button"], [role="tab"], [tabindex="0"]';
const OPEN = '[role="dialog"], [role="alertdialog"], [role="menu"], [role="listbox"], [aria-expanded="true"], summary';
/** a key pressed twice does not answer the next question: how long a new one waits */
export const PAUSE_MS = 450;

type Key = Pick<KeyboardEvent, 'key' | 'repeat' | 'defaultPrevented' | 'ctrlKey' | 'altKey' | 'metaKey' | 'shiftKey' | 'isComposing'>;

/** The name of the key as `aria-keyshortcuts` writes it, if it is one of the game's and is pressed on its own. */
export function keyName(e: Key): string | null {
  if (e.repeat || e.defaultPrevented || e.isComposing || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey) return null;
  if (e.key === ' ') return 'Space';
  if (e.key === 'Enter') return 'Enter';
  return /^[a-z0-9]$/i.test(e.key) ? e.key.toUpperCase() : null;
}

/** The game's key in this press, or null if it belongs to something else. `at` is what has the focus; `mouse`, whether
 * it got there with the mouse: a button you have clicked keeps the focus, but nobody sees it there, so space is for the
 * dice. Enter is not: after «Construir» it would end the turn. (The browser cannot say: any key turns :focus-visible on.) */
export function gameKey(e: Key, at: Pick<Element, 'closest'> | null, mouse: boolean): string | null {
  const key = keyName(e);
  if (!key || !at) return key;
  if (at.closest(WRITING) || at.closest(OPEN)) return null;
  if (at.closest(PRESSED) && (key === 'Enter' || (key === 'Space' && !mouse))) return null;
  return key;
}

let pressing = false;
/** Press a button for its key: whatever it opens knows it can go on with the keyboard. */
export function pressFor(button: HTMLElement) {
  pressing = true;
  try { button.click(); } finally { pressing = false; }
}
export const withKey = () => pressing;
