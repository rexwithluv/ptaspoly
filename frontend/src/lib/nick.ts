/** @nick rules (#111), the same as the server's: 3 to 20 lower-case letters without accents, digits or _. */
export const NICK_RE = /^[a-z0-9_]{3,20}$/;

/** what you type -> what would be saved: no leading @, lower case, no surrounding spaces */
export function normalizeNick(raw: string): string {
  return raw.trim().replace(/^@+/, '').toLowerCase();
}

/** what is wrong with its form, before asking the server whether it is free */
export function nickFormatProblem(nick: string): 'short' | 'long' | 'chars' | null {
  if (/[^a-z0-9_]/.test(nick)) return 'chars';
  if (nick.length < 3) return 'short';
  if (nick.length > 20) return 'long';
  return null;
}
