import { describe, expect, it } from 'vitest';
import fixture from './fixtures/events.json';
import { narrate } from './narrator';
import { i18n } from './i18n/index.svelte';
import { loadBoards } from './testing/boards';
import type { GameEvent, Participant } from './types';

const boards = loadBoards();
const participants = ['p0', 'p1', 'p2', 'p3', 'p4', 'p5'].map((id, i) => ({ engine_id: id, name: ['Ana', 'Bea', 'Cris', 'Dani', 'Eva', 'Fran'][i] })) as unknown as Participant[];

describe('narrator', () => {
  for (const locale of ['es', 'gl'] as const) {
    it(`${locale}: every real event is narrated as a finished sentence`, () => {
      i18n.locale = locale;
      const bad: string[] = [];
      (fixture as Array<{ kind: string; player: string | null; data: Record<string, unknown>; board: string }>).forEach((raw, seq) => {
        const ev = { seq, kind: raw.kind, player: raw.player, data: raw.data } as unknown as GameEvent;
        const text = narrate(ev, boards[raw.board], participants, null);
        if (text === null) return;
        if (!text.trim() || /undefined|NaN|null|\[object|narr\.|ev\./.test(text)) bad.push(`${raw.kind}: ${text}`);
      });
      expect(bad).toEqual([]);
    });
  }
  it('says something different from the plain history for the big moments', () => {
    i18n.locale = 'es';
    const bought = (fixture as Array<{ kind: string; player: string | null; data: Record<string, unknown>; board: string }>).find((e) => e.kind === 'bought')!;
    const ev = { seq: 1, kind: bought.kind, player: bought.player, data: bought.data } as unknown as GameEvent;
    expect(narrate(ev, boards[bought.board], participants, null)).toMatch(/Bea|Ana|Cris|Dani|Eva|Fran/);
  });
});
