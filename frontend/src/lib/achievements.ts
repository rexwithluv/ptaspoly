/*
 * Achievements (v3): the shapes of `/api/me/achievements` and how each one is told. The list, its
 * goals and its prizes live in backend services/achievements.py; here only its words and pictures.
 */
import { t } from './i18n/index.svelte';
import { groupThousands } from './money';

export type PrizeKind = 'cover' | 'frame' | 'title';
export type Prize = { kind: PrizeKind; id: string };
/** one of somebody's, on their profile: without its name, nor how many levels it has, if it is a secret you have not found */
export type Medal = { key: string | null; secret: boolean; level: number; of?: number | null; family?: string };
export type Almost = { key: string; value: number; goal: number };
export type Item = {
  key: string; secret: boolean; goals: number[]; level: number; value: number;
  /** the fewer the better (winning in few turns) */
  less: boolean;
  /** levels waiting to be claimed */
  claim: number[]; prizes: (Prize & { level: number })[]; at: string | null; detail: Record<string, unknown> | null;
};
export type Hidden = { key: null; secret: true };
export type Page = {
  total: number; got: number; families: { id: string; items: (Item | Hidden)[] }[]; reading: boolean;
  wear: { cover: string; frame: string | null; title: string | null; showcase: string[]; covers: string[]; frames: string[]; titles: string[] };
};

export const nameOf = (key: string) => t(`ach.${key}`);
/** how it is done; `level`, for the ones that say how much that level asks for */
export const howOf = (key: string, level = 1) => t(`ach.${key}.how`, { level: Math.max(level, 1) });

/** «7 de 15 noches» */
export function countText(key: string, value: number, goal: number): string {
  const unit = t(`ach.unit.${key}`);
  return `${t('ach.count_of', { n: groupThousands(value), of: groupThousands(goal) })}${unit.startsWith('ach.') ? '' : ` ${unit}`}`;
}

/** «Niveles: 5 · 15 · 40 noches»; nothing when the levels are not more of the same */
export function levelsText(i: Item): string {
  const unit = t(`ach.unit.${i.key}`);
  return i.goals.length < 2 || i.key === 'rainbow' || unit.startsWith('ach.') ? '' : t('ach.levels', { goals: i.goals.map((g) => groupThousands(g)).join(' · '), unit });
}

/** the count towards the next level, when counting says something: not for things done once, nor
 *  when the next level asks for something else than more of the same (Arco da vella) */
export function progressOf(i: Item): { value: number; goal: number } | null {
  const goal = i.goals[i.level];
  if (goal === undefined || goal === 1 || i.less || (i.key === 'rainbow' && i.level > 0)) return null;
  return { value: i.value, goal };
}

/** «Te falta poco»: as the server's `almost` (services/achievements.py), the ones at least half way, nearest first */
export function almostOf(page: Page): Almost[] {
  return page.families.flatMap((f) => f.items).filter(isItem).filter((i) => !i.secret)
    .map((i) => ({ key: i.key, ...(progressOf(i) ?? { value: 0, goal: 1 }) }))
    .filter((a) => a.value * 2 >= a.goal && a.value < a.goal)
    .sort((a, b) => b.value / b.goal - a.value / a.goal).slice(0, 3);
}

/** the line under its name on the page */
export function lineOf(i: Item): string {
  if (i.claim.length) return t('ach.to_claim');
  if (i.level === i.goals.length) return t('ach.done');
  if (i.less && i.value) return t('ach.less', { best: groupThousands(i.value) }); // winning in few turns
  const p = progressOf(i);
  return p && i.goals.length > 1 && p.value ? countText(i.key, p.value, p.goal) : howOf(i.key, i.level);
}

/** what you did, when there is something more to tell than how it is done */
export function didOf(i: Item): string {
  const known = (i.key === 'night_owl' && i.detail?.time) || (i.key === 'palindrome' && i.detail?.cash);
  return known ? t(`ach.${i.key}.did`, i.detail ?? {}) : howOf(i.key, i.level);
}

/** somebody's medals in the families they come in; of the secret ones you do not know, how many */
export function byFamily(all: Medal[]): { id: string; known: (Medal & { key: string })[]; unknown: number }[] {
  const ids = [...new Set(all.map((m) => m.family ?? 'secret'))];
  return ids.map((id) => {
    const here = all.filter((m) => (m.family ?? 'secret') === id);
    const known = here.filter((m): m is Medal & { key: string } => m.key !== null);
    return { id, known, unknown: here.length - known.length };
  });
}

/** how you stand with one that somebody else has */
export function mineOf(i: Item): { got: boolean; line: string } {
  if (i.level) return { got: true, line: i.goals.length > 1 ? t('ach.level', { n: i.level, of: i.goals.length }) : '' };
  if (i.less && i.value) return { got: false, line: t('ach.less', { best: groupThousands(i.value) }) };
  const p = progressOf(i);
  return { got: false, line: p?.value ? t('showcase.so_far', { count: countText(i.key, p.value, p.goal) }) : '' };
}

export const prizeName = (p: Prize, address: 'f' | 'm' | 'n' = 'n') => t(`${p.kind}.${p.id}`, { g: address });
/** what comes with the levels waiting to be claimed */
export const waitingPrizes = (i: Item) => i.prizes.filter((p) => i.claim.includes(p.level));
export const isItem = (i: Item | Hidden): i is Item => i.key !== null;
