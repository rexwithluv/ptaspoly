// The home screen's scene: what time of day it is where you are, and a line for the moment.
// Pure: the date comes in, so it can be tested.

export type Moment = 'morning' | 'afternoon' | 'night';
/** the time of year, when it has lines of its own */
export type Season = 'xmas' | 'sanxoan' | 'summer' | null;

export function momentOf(d: Date): Moment {
  const h = d.getHours();
  return h >= 6 && h < 13 ? 'morning' : h >= 13 && h < 21 ? 'afternoon' : 'night';
}

export function seasonOf(d: Date): Season {
  const m = d.getMonth() + 1;
  const day = d.getDate();
  if ((m === 12 && day >= 20) || (m === 1 && day <= 6)) return 'xmas';
  if (m === 6 && (day === 23 || day === 24)) return 'sanxoan';
  if (m === 7 || m === 8) return 'summer';
  return null;
}

/** how many lines each set has in the texts (`home.line.<set>.<n>`) */
export const LINES: Record<Moment | 'xmas' | 'sanxoan' | 'summer', number> = {
  morning: 4, afternoon: 4, night: 4, xmas: 3, sanxoan: 2, summer: 3
};

/**
 * The text key of the line for this moment: the season's lines when there are some (San Xoán
 * only on its night), else the time of day's. Same line all through a day and a moment, so it
 * does not change at every visit.
 */
export function momentLine(d: Date, seed = ''): string {
  const moment = momentOf(d);
  const season = seasonOf(d);
  const set = season === 'sanxoan' ? (moment === 'night' ? 'sanxoan' : moment) : (season ?? moment);
  let h = 0;
  for (const c of `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}-${moment}-${seed}`) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return `home.line.${set}.${h % LINES[set]}`;
}

/** the outlines drawn at the foot of the scene, by moment */
export const SKYLINE: Record<Moment, string[]> = {
  morning: ['spark', 'church', 'house', 'ferry'],
  afternoon: ['church', 'house', 'ferry', 'house'],
  night: ['moon', 'lamp', 'church', 'lamp']
};
