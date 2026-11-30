import { describe, expect, it } from 'vitest';
import fixture from './fixtures/events.json';
import { describeEvent } from './events';
import { i18n } from './i18n/index.svelte';
import { loadBoards } from './testing/boards';
import type { GameEvent, Participant } from './types';

/*
 * Every kind of event the engine emits (real examples: backend/scripts/dump_events.py) turns
 * into a finished sentence in every language, as the player, as the one it happened to and as
 * a bystander. backend/tests/test_event_fixture.py keeps the fixture complete.
 */
const boards = loadBoards();
const players = ['p0', 'p1', 'p2', 'p3', 'p4', 'p5'];
const participants = players.map((id, i) => ({ engine_id: id, name: ['Ana', 'Bea', 'Cris', 'Dani', 'Eva', 'Fran'][i] })) as unknown as Participant[];

describe('history sentences', () => {
  for (const locale of ['es', 'gl'] as const) {
    it(`${locale}: every event kind reads well`, () => {
      i18n.locale = locale;
      const bad: string[] = [];
      (fixture as Array<{ kind: string; player: string | null; data: Record<string, unknown>; board: string }>).forEach((raw, seq) => {
        const ev = { seq, kind: raw.kind, player: raw.player, data: raw.data, turn: 1, auto: false, at: '' } as unknown as GameEvent;
        const board = boards[raw.board];
        const other = players.find((p) => p !== raw.player && p !== raw.data.to && p !== raw.data.creditor) ?? null;
        for (const me of [raw.player, (raw.data.to as string) ?? null, other]) {
          const text = describeEvent(ev, board, participants, me);
          if (text === null) continue;
          if (!text.trim() || /undefined|NaN|null|\[object|ev\.|—/.test(text) || text.startsWith('(')) {
            bad.push(`${raw.kind} as ${me}: ${text}`);
          }
        }
      });
      expect(bad).toEqual([]);
    });
  }
});
