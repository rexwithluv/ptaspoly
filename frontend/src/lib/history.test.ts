import { describe, expect, it } from 'vitest';
import fixture from './fixtures/events.json';
import { cashDelta, historyTurns } from './history';
import { i18n } from './i18n/index.svelte';
import { loadBoards } from './testing/boards';
import type { GameEvent, Participant } from './types';

const boards = loadBoards();
const people = [{ engine_id: 'a', name: 'Ana' }, { engine_id: 'b', name: 'Bea' }] as unknown as Participant[];
let seq = 0;
const ev = (kind: string, player: string | null, data: Record<string, unknown> = {}): GameEvent =>
  ({ seq: ++seq, kind, player, data, turn: 1, auto: false, at: '' }) as unknown as GameEvent;
const plain = (s: string) => s.replace(/\u0001([^\u0002]+)\u0002/g, '[$1]');
const gtj = boards.default.squares.findIndex((s) => s.type === 'go_to_jail');

describe('history (H1)', () => {
  it('turns newest first; inside a turn, in order', () => {
    i18n.locale = 'es';
    const turns = historyTurns([
      ev('turn_started', 'a', { turn: 1, round: 1 }), ev('dice_rolled', 'a', { dice: [1, 2], doubles: false }), ev('moved', 'a', { from: 0, to: 3, steps: 3 }),
      ev('bought', 'a', { square: 's02', price: 60 }),
      ev('turn_started', 'b', { turn: 2, round: 1 })
    ], boards.default, people, 'a');
    expect(turns.map((t) => t.title)).toEqual(['Turno de Bea.', 'Tu turno.']);
    expect(turns[1].lines.map((l) => l.ev.kind)).toEqual(['dice_rolled', 'bought']);
  });

  it('the roll, the move and passing Go are one line', () => {
    i18n.locale = 'es';
    const [turn] = historyTurns([
      ev('turn_started', 'b', { turn: 1, round: 1 }), ev('dice_rolled', 'b', { dice: [3, 4], doubles: false }),
      ev('moved', 'b', { from: 35, to: 2, steps: 7 }), ev('passed_go', 'b', { amount: 200 })
    ], boards.default, people, 'a');
    expect(turn.lines).toHaveLength(1);
    expect(plain(turn.lines[0].text)).toBe('Bea sacó 3 y 4, pasó por la Salida (+200) y llegó a [cm1].');
    expect(turn.balances).toEqual([{ who: 'Bea', me: false, n: 200 }]); // yours did not change: it is not said
  });

  it('landing on «go to jail» says where you went in the same line', () => {
    i18n.locale = 'es';
    const [turn] = historyTurns([
      ev('turn_started', 'a', { turn: 1, round: 1 }), ev('dice_rolled', 'a', { dice: [2, 2], doubles: true }),
      ev('moved', 'a', { from: gtj - 4, to: gtj, steps: 4 }), ev('went_to_jail', 'a', { reason: 'square' })
    ], boards.default, people, 'a');
    expect(turn.lines).toHaveLength(1);
    expect(plain(turn.lines[0].text)).toBe('Sacaste 2 y 2 (¡dobles!) y llegaste a [gtj]. ¡Te fuiste de Cruising!');
    expect(turn.lines[0].ev.kind).toBe('went_to_jail'); // its icon
  });

  it('a card and its money are one line with a tag', () => {
    i18n.locale = 'es';
    const [turn] = historyTurns([
      ev('turn_started', 'b', { turn: 1, round: 1 }), ev('card_drawn', 'b', { deck: 'community', card: 'cm_refund' }),
      ev('collected', 'b', { amount: 100, from: null, reason: 'card' })
    ], boards.default, people, 'a');
    expect(turn.lines).toHaveLength(1);
    expect(turn.lines[0].money).toBe(100);
    expect(turn.lines[0].events.map((e) => e.kind)).toEqual(['card_drawn', 'collected']);
  });

  it('on the USC board, Matrícula instead of the Salida', () => {
    i18n.locale = 'gl';
    const [turn] = historyTurns([
      ev('turn_started', 'a', { turn: 1, round: 1 }), ev('dice_rolled', 'a', { dice: [3, 4], doubles: false }),
      ev('moved', 'a', { from: 35, to: 2, steps: 7 }), ev('passed_go', 'a', { amount: 200 })
    ], boards.usc, people, 'a');
    expect(plain(turn.lines[0].text)).toContain('pasaches por Matrícula (+200)');
  });

  it('nothing is lost: every event the old history showed is still told, alone or merged', () => {
    for (const locale of ['es', 'gl'] as const) {
      i18n.locale = locale;
      const events = (fixture as Array<{ kind: string; player: string | null; data: Record<string, unknown> }>).map((r) => ev(r.kind, r.player, r.data));
      const turns = historyTurns(events, boards.default, people, 'p0');
      const told = new Set(turns.flatMap((t) => t.lines.flatMap((l) => l.events.map((e) => e.seq))));
      // the start of a turn or of the game is a heading
      const headings = ['turn_started', 'game_started'];
      const shown = events.filter((e) => e.kind !== 'can_buy' && !headings.includes(e.kind)).map((e) => e.seq);
      expect(shown.filter((s) => !told.has(s))).toEqual([]);
      // one turn per heading (plus one for whatever comes before the first heading)
      expect(turns.length - events.filter((e) => headings.includes(e.kind)).length).toBeLessThanOrEqual(1);
    }
  });

  it('a balance says whose it is, and yours is also there in the turns of others', () => {
    const events = [
      ev('turn_started', 'a', { turn: 1, round: 1 }), ev('paid', 'a', { amount: 50, to: null, reason: 'jail_fine' }), ev('jail_encounter', 'a', { tip: 50, drink: false }),
      ev('turn_started', 'b', { turn: 2, round: 1 }), ev('paid', 'b', { amount: 120, to: 'a', reason: 'rent', square: 's01' }),
      ev('turn_started', 'a', { turn: 3, round: 2 })
    ];
    const seen = (me: string | null) => historyTurns(events, boards.default, people, me).map((x) => [x.mine, x.balances.map((b) => `${b.who} ${b.n}`)]);
    i18n.locale = 'es';
    expect(seen('a')).toEqual([[true, []], [false, ['Bea -120', 'Tú 120']], [true, ['Tú 0']]]);
    expect(seen('b')).toEqual([[false, []], [true, ['Tú -120']], [false, ['Ana 0']]]);
    expect(seen(null)).toEqual([[false, []], [false, ['Bea -120']], [false, ['Ana 0']]]); // watching
    i18n.locale = 'gl';
    expect(seen('a')[1]).toEqual([false, ['Bea -120', 'Ti 120']]);
  });

  it('cash changes of each kind', () => {
    expect(cashDelta(ev('paid', 'a', { amount: 50, to: 'b', reason: 'rent' }), 'a')).toBe(-50);
    expect(cashDelta(ev('paid', 'a', { amount: 50, to: 'b', reason: 'rent' }), 'b')).toBe(50);
    expect(cashDelta(ev('bought', 'a', { square: 's01', price: 60 }), 'a')).toBe(-60);
    expect(cashDelta(ev('trade_executed', 'a', { to: 'b', give_cash: 120, receive_cash: 30 }), 'a')).toBe(-90);
    expect(cashDelta(ev('trade_executed', 'a', { to: 'b', give_cash: 120, receive_cash: 30 }), 'b')).toBe(90);
    expect(cashDelta(ev('mortgaged', 'a', { square: 's01', amount: 30 }), 'a')).toBe(30);
  });
});
