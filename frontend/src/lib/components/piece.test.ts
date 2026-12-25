import { describe, expect, it } from 'vitest';
import { PIECES, PIECE_GLYPHS, pieceInk, parseDots, LIGHT, DARK } from './Piece.svelte';
import { es } from '$lib/i18n/es';
import { gl } from '$lib/i18n/gl';

describe('fichas', () => {
  it('son 14, con la nécora al final, y todas tienen nombre en es y gl', () => {
    expect(PIECES).toHaveLength(14);
    expect(PIECES.at(-1)).toBe('crab');
    for (const p of PIECES) {
      expect((es as Record<string, unknown>)[`piece.${p}`], p).toBeTruthy();
      expect((gl as Record<string, unknown>)[`piece.${p}`], p).toBeTruthy();
    }
  });

  it('cada dibujo tiene silueta y solo capas conocidas', () => {
    const roles = new Set(['body', 'part', 'line', 'cut', 'thin', 'thick', 'hole', 'dot']);
    for (const [k, g] of Object.entries(PIECE_GLYPHS)) {
      expect(g.L.some(([r]) => r === 'body'), k).toBe(true);
      for (const [r, d] of g.L) {
        expect(roles.has(r), `${k}: ${r}`).toBe(true);
        if (r === 'dot') for (const c of parseDots(d)) expect(c.every(Number.isFinite), `${k}: ${d}`).toBe(true);
      }
    }
  });

  it('el dibujo se pinta oscuro en los discos claros', () => {
    for (const c of ['#0072b2', '#d55e00', '#009e73', '#3d3d3d', '#c8102e', '#1f3a6e', '#8a2be2', '#2f6b2a']) expect(pieceInk(c), c).toBe(LIGHT);
    for (const c of ['#f0e442', '#e69f00', '#56b4e9', '#cc79a7', '#c9b27c', '#b8f0d8']) expect(pieceInk(c), c).toBe(DARK);
  });
});

import { PALETTE_SHOWN, PLAYER_PALETTE } from '$lib/colors';
describe('colores', () => {
  it('el selector enseña los mismos colores que reparte la partida, cada uno con su nombre', () => {
    expect([...PALETTE_SHOWN.map((c) => c.color)].sort()).toEqual([...PLAYER_PALETTE].sort());
    for (const { name } of PALETTE_SHOWN) {
      expect((es as Record<string, unknown>)[name], name).toBeTruthy();
      expect((gl as Record<string, unknown>)[name], name).toBeTruthy();
    }
  });
});

import { BOARD_PIECES } from '$lib/board-pieces';
describe('fichas propias de un tablero', () => {
  it('no se ofrecen en el perfil, y todas tienen nombre en es y gl', () => {
    for (const p of Object.keys(BOARD_PIECES)) {
      expect(PIECES, p).not.toContain(p);
      expect((es as Record<string, unknown>)[`piece.${p}`], p).toBeTruthy();
      expect((gl as Record<string, unknown>)[`piece.${p}`], p).toBeTruthy();
    }
  });
  it('cada dibujo se pinta con el color del disco o el de la tinta', () => {
    for (const [k, layers] of Object.entries(BOARD_PIECES)) {
      expect(layers.some(([, fill, stroke]) => fill === 'ink' || stroke === 'ink'), k).toBe(true);
      for (const [d, , stroke, width] of layers) { expect(d, k).toMatch(/^M/i); expect(width > 0, k).toBe(!!stroke); }
    }
  });
});
