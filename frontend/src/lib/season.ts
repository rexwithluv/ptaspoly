/*
 * The holidays the app dresses up for, by the date on the device. Nothing comes from the server: it
 * starts and ends by itself, and Ajustes turns it off («Decoración de las fiestas»).
 */
export type Season = 'nadal' | 'entroido' | 'sanxoan' | 'orgullo' | 'samain';

const DAY = 86_400_000;
const utc = (y: number, m: number, d: number) => Date.UTC(y, m - 1, d);

/** Easter Sunday (Gregorian): Entroido is counted back from it */
export function easter(y: number): number {
  const a = y % 19, b = Math.floor(y / 100), c = y % 100, d = Math.floor(b / 4), e = b % 4;
  const g = Math.floor((8 * b + 13) / 25), h = (19 * a + b - d - g + 15) % 30, i = Math.floor(c / 4), k = c % 4;
  const l = (32 + 2 * e + 2 * i - h - k) % 7, m = Math.floor((a + 11 * h + 19 * l) / 433);
  const month = Math.floor((h + l - 7 * m + 90) / 25);
  return utc(y, month, (h + l - 7 * m + 33 * month + 19) % 32);
}

export function seasonOf(now: Date): Season | null {
  const y = now.getFullYear(), day = utc(y, now.getMonth() + 1, now.getDate());
  const from = (m1: number, d1: number, m2: number, d2: number) => day >= utc(y, m1, d1) && day <= utc(y, m2, d2);
  if (from(12, 8, 12, 31) || from(1, 1, 1, 6)) return 'nadal';
  if (from(6, 23, 6, 24)) return 'sanxoan';
  if (from(6, 25, 6, 30)) return 'orgullo';
  if (from(10, 29, 11, 2)) return 'samain';
  // from the Thursday before (Xoves de Comadres) to Ash Wednesday
  const before = Math.round((easter(y) - day) / DAY);
  return before <= 52 && before >= 46 ? 'entroido' : null;
}

/** the night and the day of the Three Kings: crowns instead of caps */
export const isReis = (now: Date) => now.getMonth() === 0 && (now.getDate() === 5 || now.getDate() === 6);
