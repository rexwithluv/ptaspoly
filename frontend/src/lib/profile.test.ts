import { describe, expect, it } from 'vitest';
import { PALETTE_SHOWN } from './colors';
import { LIGHT, luminance } from './components/Piece.svelte';
import { wrap } from './deed';
import { i18n } from './i18n/index.svelte';
import { coverColor, dayText, resultText, sinceText, type Recent } from './profile';

i18n.locale = 'es';

describe('the cover', () => {
  it('holds light text whatever the colour (4.5:1), also with a wrong one', () => {
    for (const c of [...PALETTE_SHOWN.map((p) => p.color), '#ffffff', '#000000', 'nonsense']) {
      const back = coverColor(c);
      expect(back).toMatch(/^#[0-9a-f]{6}$/);
      expect((luminance(LIGHT) + 0.05) / (luminance(back) + 0.05), c).toBeGreaterThanOrEqual(4.5);
    }
  });
});

describe('dates', () => {
  const now = new Date(2026, 11, 24, 10);
  it('says since when, with the year only if it was another one', () => {
    expect(sinceText('2026-11-03', now)).toBe('juega desde noviembre');
    expect(sinceText('2025-11-03', now)).toBe('juega desde noviembre de 2025');
  });
  it('says today, yesterday or the day', () => {
    expect(dayText(new Date(2026, 11, 24, 0, 5).toISOString(), now)).toBe('hoy');
    expect(dayText(new Date(2026, 11, 23, 23, 50).toISOString(), now)).toBe('ayer');
    expect(dayText(new Date(2026, 11, 18, 12).toISOString(), now)).toBe('18 dic');
    expect(dayText('2025-03-02T12:00:00', now)).toBe('2 mar 2025'); // the server's times come without the Z
  });
});

describe('how a game went', () => {
  const game = (r: Partial<Recent>): Recent => ({ id: null, name: null, board: null, finished_at: null, players: 4, result: 'played', place: 2, ...r });
  it('talks to whoever played it, or about them', () => {
    expect(resultText(game({}), { mine: false, address: 'f' })).toBe('2.ª de 4');
    expect(resultText(game({}), { mine: false, address: 'm' })).toBe('2.º de 4');
    expect(resultText(game({}), { mine: false, address: 'n' })).toBe('Puesto 2 de 4');
    expect(resultText(game({ result: 'won', place: 1 }), { mine: true, address: 'f' })).toBe('Ganaste');
    expect(resultText(game({ result: 'won', place: 1 }), { mine: false, address: 'f' })).toBe('Ganó');
    expect(resultText(game({ result: 'left', place: null }), { mine: false, address: 'n' })).toBe('Se retiró');
    expect(resultText(game({ result: 'bankrupt', place: null }), { mine: true, address: 'n' })).toBe('Bancarrota');
  });
});

describe('the deed', () => {
  it('breaks a long phrase in lines, and a word that does not fit', () => {
    const width = (s: string) => s.length;
    expect(wrap('compro primero y pregunto', 10, width)).toEqual(['compro', 'primero y', 'pregunto']);
    expect(wrap('aaaaaaaaaaaa bb', 5, width)).toEqual(['aaaaa', 'aaaaa', 'aa bb']);
    expect(wrap('', 5, width)).toEqual([]);
  });
});
