import { describe, expect, it } from 'vitest';
import { cashDelta } from './history';
import { groupBuildLabel, groupBuildWhy } from './groupbuild';
import { i18n, t } from './i18n/index.svelte';
import { loadBoards } from './testing/boards';
import type { GameEvent, GroupBuild } from './types';

const board = loadBoards().default;
const group = board.groups.find((g) => board.squares.filter((s) => s.group === g.id).length === 3)!;
const streets = board.squares.filter((s) => s.group === group.id).map((s) => s.id);
const step = (over: Partial<GroupBuild> = {}): GroupBuild => ({ squares: streets, level: 2, cost: 150, missing: 0, blocked: null, ...over });
const label = (s: GroupBuild) => { const l = groupBuildLabel(board, group.id, s); return t(l.key, l.params); };

describe('building in a whole group (#323)', () => {
  it('says what it builds and the total', () => {
    i18n.locale = 'es';
    expect(label(step())).toBe('+1 casiña en cada calle · 150 ptas');
    expect(label(step({ level: 5 }))).toBe('+1 iglesia en cada calle · 150 ptas');
    expect(label(step({ squares: streets.slice(1), cost: 100 }))).toBe('Igualar las calles · 100 ptas');
  });
  it('says why it cannot', () => {
    expect(groupBuildWhy(step())).toBeNull();
    const missing = (over: Partial<GroupBuild>) => { const w = groupBuildWhy(step({ missing: 60, ...over }))!; return t(w.key, w.params); };
    expect(missing({})).toBe('Te faltan 60 ptas para ponerla en las tres.');
    expect(missing({ squares: streets.slice(1) })).toBe('Te faltan 60 ptas para ponerla en las dos.');
    expect(missing({ squares: streets.slice(2) })).toBe('Te faltan 60 ptas.');
    for (const blocked of ['no_houses_left', 'no_hotels_left'] as const) {
      const why = groupBuildWhy(step({ blocked, missing: 60 }))!;
      expect(t(why.key, why.params)).toMatch(/banca/);
    }
  });
  it('counts in the balance of the turn', () => {
    const ev = { kind: 'group_built', player: 'a', data: { cost: 150 } } as unknown as GameEvent;
    expect([cashDelta(ev, 'a'), cashDelta(ev, 'b')]).toEqual([-150, 0]);
  });
});
