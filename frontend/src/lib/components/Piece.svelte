<script lang="ts" module>
  /*
   * The tokens (#111, #151): a disc in the player's colour with one drawing, the same for all 14 —
   * a clear silhouette of about the same size, strokes of 2 and at most a couple of details cut out
   * in the disc's colour. Each glyph lives in a 24×24 box, as a list of layers drawn in order:
   *   body  — filled silhouette in the ink colour
   *   part  — like body, outlined in the disc colour so it separates from what it overlaps
   *   line  — an ink stroke of 2
   *   cut / thin / thick — strokes in the disc colour (1.6 / 1.1 / 2.2), carved into the ink
   *   hole  — a shape filled with the disc colour
   *   dot   — circles in the disc colour, written "cx cy r;cx cy r"
   * `barnacle` and `granary` keep their keys (saved games use them) but are drawn and named as a
   * mussel and a canizo now.
   */
  export type Layer = [role: 'body' | 'part' | 'line' | 'cut' | 'thin' | 'thick' | 'hole' | 'dot', d: string];
  export const PIECE_GLYPHS: Record<string, { L: Layer[] }> = {
    octopus: { L: [
      ['line', 'M8.6 12.6c-1.6 1.3-3.4 1.6-4.6.8c-.9-.6-.6-1.9.5-1.7M9.6 13.4c-.5 2.5-2 4.3-4 4.6c-1.2.1-1.7-1.2-.6-1.7M11 13.8c0 2.8-.8 5-2.6 6c-1 .5-1.9-.6-1-1.3M15.4 12.6c1.6 1.3 3.4 1.6 4.6.8c.9-.6.6-1.9-.5-1.7M14.4 13.4c.5 2.5 2 4.3 4 4.6c1.2.1 1.7-1.2.6-1.7M13 13.8c0 2.8.8 5 2.6 6c1 .5 1.9-.6 1-1.3'],
      ['body', 'M12 2.6c3.4 0 5.8 2.6 5.8 5.9c0 2.3-1 3.7-2 4.5c-.6.6-1.3.9-2 .9h-3.6c-.7 0-1.4-.3-2-.9c-1-.8-2-2.2-2-4.5c0-3.3 2.4-5.9 5.8-5.9z'],
      ['dot', '9.9 9.8 1.2;14.1 9.8 1.2']
    ] },
    empanada: { L: [
      ['body', 'M12 4A1.56 1.56 0 0 1 14.47 4.39A1.56 1.56 0 0 1 16.7 5.53A1.56 1.56 0 0 1 18.47 7.3A1.56 1.56 0 0 1 19.61 9.53A1.56 1.56 0 0 1 20 12A1.56 1.56 0 0 1 19.61 14.47A1.56 1.56 0 0 1 18.47 16.7A1.56 1.56 0 0 1 16.7 18.47A1.56 1.56 0 0 1 14.47 19.61A1.56 1.56 0 0 1 12 20A1.56 1.56 0 0 1 9.53 19.61A1.56 1.56 0 0 1 7.3 18.47A1.56 1.56 0 0 1 5.53 16.7A1.56 1.56 0 0 1 4.39 14.47A1.56 1.56 0 0 1 4 12A1.56 1.56 0 0 1 4.39 9.53A1.56 1.56 0 0 1 5.53 7.3A1.56 1.56 0 0 1 7.3 5.53A1.56 1.56 0 0 1 9.53 4.39A1.56 1.56 0 0 1 12 4z'],
      ['cut', 'M6.34 8.6L17.66 8.6M5.4 12L18.6 12M6.34 15.4L17.66 15.4M15.4 6.34L15.4 17.66M12 5.4L12 18.6M8.6 6.34L8.6 17.66'],
      ['cut', 'M5.4 12a6.6 6.6 0 1 0 13.2 0a6.6 6.6 0 1 0 -13.2 0']
    ] },
    bagpipe: { L: [
      ['line', 'M9.4 10.6L5.6 4.2M12.2 10l.2-5.2M14.8 10.6l2.4-3.4M15.6 17l2.4 3'],
      ['body', 'M5.4 4.4m-1.7 0a1.7 1.7 0 1 0 3.4 0a1.7 1.7 0 1 0-3.4 0M12.4 4.4m-1.3 0a1.3 1.3 0 1 0 2.6 0a1.3 1.3 0 1 0-2.6 0M16.8 19.4l2.6-1.6 1.2 3.4-3 .4z'],
      ['body', 'M5.6 15.2c-.3-3 2.6-5.2 6.4-5.3c3.8-.1 6.2 1.8 5.8 4.6c-.4 3-3.4 4.8-6.8 4.7c-3.1-.1-5.2-1.6-5.4-4z'],
      ['cut', 'M7.2 16.2l1.1.9 1.1-.9 1.1.9 1.1-.9 1.1.9 1.1-.9 1.1.9 1.1-.9']
    ] },
    scallop: { L: [
      ['body', 'M12 19.9L6.4 20.6L8.2 17.4zM12 19.9L17.6 20.6L15.8 17.4z'],
      ['body', 'M12 19.9L2.62 14.66A2.14 2.14 0 0 1 3.14 10.86A2.14 2.14 0 0 1 5.13 7.59A2.14 2.14 0 0 1 8.25 5.38A2.14 2.14 0 0 1 12 4.6A2.14 2.14 0 0 1 15.75 5.38A2.14 2.14 0 0 1 18.87 7.59A2.14 2.14 0 0 1 20.86 10.86A2.14 2.14 0 0 1 21.38 14.66z'],
      ['thick', 'M10.06 17.68L4.55 11.36M10.5 16.97L6.22 8.61M11.18 16.48L8.85 6.76M12 16.31L12 6.1M12.82 16.48L15.15 6.76M13.5 16.97L17.78 8.61M13.94 17.68L19.45 11.36']
    ] },
    umbrella: { L: [
      ['line', 'M12 12v6.2a2.4 2.4 0 0 1-4.8 0M12 4.4V3.2'],
      ['body', 'M3.6 12.4A8.4 8 0 0 1 20.4 12.4q-1.4-1.6-2.8 0q-1.4-1.6-2.8 0q-1.4-1.6-2.8 0q-1.4-1.6-2.8 0q-1.4-1.6-2.8 0q-1.4-1.6-2.8 0z'],
      ['cut', 'M9.4 11.8Q9.8 7.4 12 4.8M14.6 11.8Q14.2 7.4 12 4.8']
    ] },
    granary: { L: [
      ['line', 'M4.6 9.6L12 5.2l7.4 4.4M12 .9v4.3M10.5 2.5h3M8 15v4.4M16 15v4.4M6.6 19.4h2.8M14.6 19.4h2.8'],
      ['body', 'M6 9.6h12v5.4H6z'],
      ['cut', 'M9 12.3h6']
    ] },
    cow: { L: [
      ['line', 'M8.8 7.2C7.2 7 6 5.6 6.2 3.6M15.2 7.2c1.6-.2 2.8-1.6 2.6-3.6'],
      ['body', 'M7.6 8.8C5.8 8.2 4 8.6 3 9.8c1.2 1 3.2 1.2 4.8.4zM16.4 8.8c1.8-.6 3.6-.2 4.6 1c-1.2 1-3.2 1.2-4.8.4z'],
      ['body', 'M8.4 6.4h7.2c1 0 1.7.8 1.6 1.8l-.6 6H7.4l-.6-6c-.1-1 .6-1.8 1.6-1.8z'],
      ['part', 'M6.6 16.4a5.4 3.6 0 1 0 10.8 0a5.4 3.6 0 1 0-10.8 0z'],
      ['dot', '9.7 10.2 1.1;14.3 10.2 1.1;10.1 16.6 .95;13.9 16.6 .95']
    ] },
    witch: { L: [
      ['body', 'M3.6 16.8c0-1.4 3.8-2.4 8.4-2.4s8.4 1 8.4 2.4-3.8 2.4-8.4 2.4-8.4-1-8.4-2.4z'],
      ['body', 'M8 15.6L11 5.4Q12 2.4 15.2 3.6L13.6 5.6L16 15.6z'],
      ['cut', 'M8.8 12.6h6.4'],
      ['part', 'M11 11.5h2v2.2h-2z']
    ] },
    lighthouse: { L: [
      ['body', 'M8.6 7.8L2.8 5.4v4.8zM15.4 7.8l5.8-2.4v4.8z'],
      ['line', 'M6.2 20.6h11.6M9 10.2h6M12 4.2V2.8'],
      ['body', 'M9.4 20.4l1.3-10h2.6l1.3 10z'],
      ['body', 'M10.4 6.2h3.2v3.6h-3.2zM9.8 6.4a2.2 2.2 0 0 1 4.4 0z'],
      ['cut', 'M10.4 13.6h3.2M10 17h4'],
      ['dot', '12 8 .9']
    ] },
    barnacle: { L: [
      ['body', 'M6.7 19.57C7.35 15.19 8.88 9.55 10.97 6.18C12.81 3.17 15.75 2.81 17.79 4.5C19.82 6.2 20.31 8.96 18.11 11.71C15.91 14.47 11.08 17.53 6.7 19.57Z'],
      ['hole', 'M7.95 17.98C8.45 14.64 9.62 10.33 11.22 7.75C12.62 5.46 14.86 5.18 16.42 6.48C17.97 7.77 18.35 9.87 16.67 11.98C14.99 14.09 11.3 16.43 7.95 17.98Z'],
      ['body', 'M9.36 15.37C9.42 12.72 10.42 9.37 11.68 7.56C12.84 5.9 14.43 5.89 15.6 6.94C16.78 7.98 17.05 9.52 15.81 11.13C14.47 12.88 11.73 14.55 9.36 15.37Z'],
      ['cut', 'M12.69 8.04Q12.95 10.24 15.26 9.84M11.37 10.26Q11.65 12.26 13.63 11.84']
    ] },
    queimada: { L: [
      ['body', 'M6.4 12.2c-.8-2 .4-3.8 1.6-4.8c0 1.2.4 2 1.2 2.4c-.4-2.4.6-4.8 2.4-6.2c-.2 2.2 1 3.8 1.8 5.2c.4-.6.6-1.2.6-2c1.4 1.6 1.8 3.8 1 5.4z'],
      ['hole', 'M9 12.2c-.4-1.2.2-2.4 1-3c.2 1 .8 1.4 1.2 2c.2-.4.3-.8.3-1.2c.6.8.8 1.6.4 2.2z'],
      ['line', 'M19.8 7.6L22 3'],
      ['body', 'M16.8 7.6h4.6c0 1.5-1 2.6-2.3 2.6s-2.3-1.1-2.3-2.6z'],
      ['body', 'M3.8 12.8h16.4c0 4-3.6 7-8.2 7s-8.2-3-8.2-7zM3.8 12.8c-1.4 0-2 .8-1.8 1.6s1.2 1 2.2.8zM20.2 12.8c1.4 0 2 .8 1.8 1.6s-1.2 1-2.2.8z'],
      ['cut', 'M4.4 14.4h15.2']
    ] },
    sardine: { L: [
      ['body', 'M16.2 12l4.6-4q-1.2 4 0 8z'],
      ['body', 'M3 12c3.2-4.6 10-5 13.6-.6v1.2C13 17 6.2 16.6 3 12z'],
      ['dot', '6.6 11.2 1.05'],
      ['cut', 'M9 9.6q1.1 2.4 0 4.8']
    ] },
    censer: { L: [
      ['line', 'M12.12 2.38L12.76 4.49M12.76 4.49L11.1 10.01M12.76 4.49L17.22 8.14M5.4 9.6Q4.4 12.6 5.6 15.8M3 11Q2.4 13 3.2 15'],
      ['line', 'M9 17.6C7.6 18.6 6.2 18.2 6 17C5.8 15.8 4.6 15.4 3.6 16.2'],
      ['body', 'M10.84 10.51C10.68 9.31 11.92 7.88 13.64 7.36C15.36 6.83 17.18 7.32 17.72 8.41ZM10.44 11.26L18.47 8.8L19.84 10.9L10.47 13.76ZM10.17 14.48L20.5 11.32C21.43 14.38 19.78 17.19 16.91 18.07C14.04 18.94 11.1 17.54 10.17 14.48ZM15.32 18.34L18.38 17.41L19.79 19.28L15.2 20.68Z'],
      ['cut', 'M11.77 16.29L20.18 13.72'],
      ['dot', '12.51 11.88 .6;14.81 11.18 .6;17.1 10.48 .6']
    ] },
    crab: { L: [
      ['line', 'M6.8 10.6L5 8.6M5.6 13.4L2.8 13.2L1.8 15M6.2 15.4L3.6 16.8L3.4 18.6M17.2 10.6L19 8.6M18.4 13.4L21.2 13.2L22.2 15M17.8 15.4L20.4 16.8L20.6 18.6M10.4 9.2L10 7.4M13.6 9.2L14 7.4'],
      ['body', 'M5.2 13C5.2 10.8 6.6 9.4 8 9L9 9.8L10 8.8L11 9.6L12 8.6L13 9.6L14 8.8L15 9.8L16 9C17.4 9.4 18.8 10.8 18.8 13C18.8 16.2 15.8 18.4 12 18.4C8.2 18.4 5.2 16.2 5.2 13ZM2.6 8.4C1.8 6 3 3.4 5.4 3.2C6.4 3.1 7 3.5 7.2 4.2L5.4 5.2L7.4 5.8C7.4 7.8 6 9.4 4.4 9.6C3.6 9.6 3 9.2 2.6 8.4ZM7.2 17L5.8 19.4C5.4 20.4 6.2 21.2 7.2 20.8C8 20.4 8.4 19.2 8.4 18ZM21.4 8.4C22.2 6 21 3.4 18.6 3.2C17.6 3.1 17 3.5 16.8 4.2L18.6 5.2L16.6 5.8C16.6 7.8 18 9.4 19.6 9.6C20.4 9.6 21 9.2 21.4 8.4ZM16.8 17L18.2 19.4C18.6 20.4 17.8 21.2 16.8 20.8C16 20.4 15.6 19.2 15.6 18ZM10 6.6m-1.2 0a1.2 1.2 0 1 0 2.4 0a1.2 1.2 0 1 0-2.4 0M14 6.6m-1.2 0a1.2 1.2 0 1 0 2.4 0a1.2 1.2 0 1 0-2.4 0'],
      ['dot', '10 6.6 .55;14 6.6 .55;9 12.6 .6;12 12 .6;15 12.6 .6;10.4 15 .6;13.6 15 .6']
    ] }
  };
  /** in the order they are offered; the same list as PIECES in backend models.py */
  export const PIECES = Object.keys(PIECE_GLYPHS);

  export const LIGHT = '#fffaf0';
  export const DARK = '#1f1a14';

  export function luminance(hex: string): number {
    const m = /^#?([0-9a-f]{6})/i.exec(hex);
    if (!m) return 0;
    const n = parseInt(m[1], 16);
    const ch = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => {
      const c = v / 255;
      return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
  }

  /**
   * The drawing is light on the disc, unless the disc is so light (yellow, sky blue, orange…) that a
   * light drawing would not reach 3:1 against it (WCAG 1.4.11); then it is drawn dark.
   */
  export function pieceInk(color: string): string {
    const l = luminance(color);
    return (luminance(LIGHT) + 0.05) / (l + 0.05) >= 3 ? LIGHT : DARK;
  }

  export function parseDots(d: string): [number, number, number][] {
    return d.split(';').map((t) => t.trim().split(/\s+/).map(Number) as [number, number, number]);
  }
</script>

<script lang="ts">
  import { BOARD_PIECES } from '$lib/board-pieces';

  /*
   * `ring`: a light halo and a dark outline around the disc, so the token stands out on any
   * square, colour band or theme, whatever the player's colour (issue #75).
   */
  let { piece, color = '#5b7a3a', size = 28, title = '', ring = false }: { piece: string; color?: string; size?: number; title?: string; ring?: boolean } = $props();
  const glyph = $derived(PIECE_GLYPHS[piece]);
  const own = $derived(BOARD_PIECES[piece]);
  const ink = $derived(pieceInk(color));
  const paint = (p: 'ink' | 'disc' | '') => (p === 'ink' ? ink : p === 'disc' ? color : 'none');
</script>

<svg width={size} height={size} viewBox={ring ? '-1.5 -1.5 35 35' : '0 0 32 32'} role="img" aria-label={title || piece}>
  {#if ring}<circle cx="16" cy="16" r="16.4" fill={DARK} /><circle cx="16" cy="16" r="15.6" fill={LIGHT} />{/if}
  <circle cx="16" cy="16" r={ring ? 14.2 : 15} fill={color} />
  {#if own}
    <g transform="translate(3.07 3.07) scale(0.54)" stroke-linecap="round" stroke-linejoin="round">
      {#each own as [d, fill, stroke, width, transform], i (i)}<path {d} {transform} fill={paint(fill)} stroke={paint(stroke)} stroke-width={width} />{/each}
    </g>
  {:else if glyph}
    <g transform="translate(4 4)" stroke-linecap="round" stroke-linejoin="round">
      {#each glyph.L as [role, d], i (i)}
        {#if role === 'dot'}
          {#each parseDots(d) as [cx, cy, r], j (j)}<circle {cx} {cy} {r} fill={color} />{/each}
        {:else if role === 'body'}<path {d} fill={ink} stroke={ink} stroke-width="1" />
        {:else if role === 'part'}<path {d} fill={ink} stroke={color} stroke-width="1" />
        {:else if role === 'line'}<path {d} fill="none" stroke={ink} stroke-width="2" />
        {:else if role === 'hole'}<path {d} fill={color} />
        {:else}<path {d} fill="none" stroke={color} stroke-width={role === 'thick' ? 2.2 : role === 'thin' ? 1.1 : 1.6} />
        {/if}
      {/each}
    </g>
  {:else}
    <circle cx="16" cy="16" r="6" fill={ink} />
  {/if}
</svg>
