/*
 * A rough, friendly strength hint while typing a new password (#79). The server has the last
 * word (minimum length, common passwords, not your email); this only nudges towards long
 * phrases, which are both strong and easy to remember.
 */
export type Strength = 'short' | 'weak' | 'ok' | 'strong';

export const MIN_PASSWORD = 10;

export function passwordStrength(password: string): Strength {
  if (password.length < MIN_PASSWORD) return 'short';
  const kinds = [/[a-záéíóúñü]/, /[A-ZÁÉÍÓÚÑÜ]/, /\d/, /[^\p{L}\d]/u].filter((re) => re.test(password)).length;
  const distinct = new Set(password.toLowerCase()).size;
  const words = password.trim().split(/\s+/).filter((w) => w.length >= 3).length;
  if (distinct < 5) return 'weak';
  if (password.length >= 20 || words >= 4 || (password.length >= 14 && kinds >= 3)) return 'strong';
  if (password.length >= 12 || kinds >= 3) return 'ok';
  return 'weak';
}
