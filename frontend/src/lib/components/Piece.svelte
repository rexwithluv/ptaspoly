<script lang="ts" module>
  /*
   * The tokens (#111): a disc in the player's colour with a light drawing, in the same line style
   * as the board icons (rounded strokes and a little fill). Each glyph lives in a 24×24 box:
   * F = light filled shapes, S = light lines, C = details in the disc's own colour.
   */
  export const PIECE_GLYPHS: Record<string, { F?: string; S?: string; C?: string }> = {
    octopus: { F: 'M7 11.5a5 5 0 0 1 10 0V13H7z', S: 'M8 13q-1 4-3.5 5.5M10.8 13q0 4-1.6 6.5M13.2 13q0 4 1.6 6.5M16 13q1 4 3.5 5.5', C: 'M9.8 10.6h.01M14.2 10.6h.01' },
    empanada: { F: 'M4 15.5a8 7.5 0 0 1 16 0z', C: 'M5 15.5l1.5-1.4 1.5 1.4 1.5-1.4 1.5 1.4 1.5-1.4 1.5 1.4 1.5-1.4 1.5 1.4 1.5-1.4 1.5 1.4M10 11l.8.8M14 11l-.8.8' },
    bagpipe: { F: 'M6 14.5a5.5 4 0 1 0 11 0a5.5 4 0 1 0-11 0', S: 'M9 11.5L6.5 4.5M12 11l1-8M15 12.5l5-5M8 17.5l-3 4', C: 'M9 14.5h5' },
    scallop: { F: 'M12 19.5L4.5 10a7.5 6 0 0 1 15 0z', S: 'M10 20.5h4', C: 'M12 19.5l-4.5-9.5M12 19.5V8.5M12 19.5l4.5-9.5' },
    umbrella: { F: 'M4 12.5a8 7 0 0 1 16 0z', S: 'M12 12.5v6a2.2 2.2 0 0 1-4.4 0', C: 'M9 12.5q1.5-3.5 3-7.5M15 12.5q-1.5-3.5-3-7.5' },
    granary: { F: 'M6 9.5h12v5.5H6z', S: 'M4.5 9.5L12 5l7.5 4.5M12 2.5v2.5M10.8 3.5h2.4M8 15v4.5M16 15v4.5M6.5 19.5h3M14.5 19.5h3', C: 'M9 12h6' },
    cow: { F: 'M7.5 9h9v6a4.5 4 0 0 1-9 0z', S: 'M7.5 10L4 7.5M16.5 10L20 7.5', C: 'M10 11.5h.01M14 11.5h.01M10.2 15.3h3.6' },
    witch: { F: 'M12 3.5l-4 14h8z', S: 'M5 17.5h14', C: 'M9.5 12.5h5' },
    lighthouse: { F: 'M9.8 20l1.2-10.5h2L14.2 20z', S: 'M10.5 9.5V7h3v2.5M10 7l2-2 2 2M15.5 7.5h4M8.5 7.5h-4M7 20h10', C: 'M11 14h2M10.6 17h2.8' },
    barnacle: { F: 'M8.5 20c-.5-4 0-8 1.5-10h2.2c.6 3.5.6 7 0 10zM13.6 20c0-3.5.8-7 2.8-9h1.6c.6 3 0 6-1.4 9z', S: 'M10 10l1-2.5 1.2 2.5M16.4 11l.8-2.4.9 2.4' },
    // new in v2.4.0: a queimada bowl in flames, a sardine of San Xoán and the botafumeiro
    queimada: { F: 'M4 13.5h16a8 6 0 0 1-16 0z', S: 'M9 11q-1.5-3 1-5.5q0 2.5 1.2 3.5M13.5 11q-1-3.5 2-6.5q.3 3.2 1 4.2', C: 'M7 16q5 2 10 0' },
    sardine: { F: 'M3.5 12q6-5.5 13 0q-7 5.5-13 0z', S: 'M16.5 12l4-3.5v7z', C: 'M7 11h.01M9.5 10.2q.8 1.8 0 3.6M11.5 12h3' },
    censer: { F: 'M8 13h8l-1.2 5.5H9.2z', S: 'M12 2.5v6.5M9 13q3-4.5 6 0M16.5 8q1.6-1.2 3.2 0M17.5 4.8q1.6-1.2 3.2 0', C: 'M9.6 15.5h4.8' }
  };
  /** in the order they are offered; the same list as PIECES in backend models.py */
  export const PIECES = Object.keys(PIECE_GLYPHS);
</script>

<script lang="ts">
  /*
   * `ring`: a light halo and a dark outline around the disc, so the token stands out on any
   * square, colour band or theme, whatever the player's colour (issue #75).
   */
  let { piece, color = '#5b7a3a', size = 28, title = '', ring = false }: { piece: string; color?: string; size?: number; title?: string; ring?: boolean } = $props();
  const LIGHT = '#fffaf0';
  const glyph = $derived(PIECE_GLYPHS[piece]);
</script>

<svg width={size} height={size} viewBox={ring ? '-1.5 -1.5 35 35' : '0 0 32 32'} role="img" aria-label={title || piece}>
  {#if ring}<circle cx="16" cy="16" r="16.4" fill="#1f1a14" /><circle cx="16" cy="16" r="15.6" fill={LIGHT} />{/if}
  <circle cx="16" cy="16" r={ring ? 14.2 : 15} fill={color} />
  {#if glyph}
    <g transform="translate(4 4)" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.9">
      {#if glyph.F}<path d={glyph.F} fill={LIGHT} stroke={LIGHT} />{/if}
      {#if glyph.S}<path d={glyph.S} fill="none" stroke={LIGHT} />{/if}
      {#if glyph.C}<path d={glyph.C} fill="none" stroke={color} stroke-width="1.5" />{/if}
    </g>
  {:else}
    <circle cx="16" cy="16" r="6" fill={LIGHT} />
  {/if}
</svg>
