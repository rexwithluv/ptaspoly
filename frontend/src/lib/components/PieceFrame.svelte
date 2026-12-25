<script lang="ts">
  /* A token inside the frame won with an achievement (v3). The frame is a drawing: its colours are its own, on any theme. */
  import { DARK } from './Piece.svelte';
  import Piece from './Piece.svelte';

  let { frame, piece, color, size }: { frame: string | null; piece: string; color: string; size: number } = $props();
  const at = (r: number, turn: number) => [56 + r * Math.cos(turn), 56 + r * Math.sin(turn)].map((v) => v.toFixed(1)).join(' ');
  const ring = (n: number) => Array.from({ length: n }, (_, i) => (i * 2 * Math.PI) / n);
  const star = (out: number, inn: number) => `M${ring(32).map((a, i) => at(i % 2 ? inn : out, a)).join('L')}Z`;
  const slice = (i: number) => `M${at(48, (i * Math.PI) / 4 - Math.PI / 2)}A48 48 0 0 1 ${at(48, ((i + 1) * Math.PI) / 4 - Math.PI / 2)}`;
</script>

{#if frame}
  <span class="framed" style="--s: {size}px">
    <svg viewBox="0 0 112 112" fill="none" focusable="false" aria-hidden="true">
      {#if frame === 'flames'}
        <path d={star(55, 44)} fill="#d8481f" stroke={DARK} stroke-width="2" stroke-linejoin="round" /><path d={star(49, 42)} fill="#f2b233" />
      {:else if frame === 'neon'}
        <circle cx="56" cy="56" r="49" stroke="#141a46" stroke-width="14" />
        <circle class="glow" cx="56" cy="56" r="51.5" stroke="#fd0274" stroke-width="3" /><circle class="glow" cx="56" cy="56" r="46" stroke="#c0ed21" stroke-width="2.5" />
      {:else}
        {#if frame === 'board'}
          {#each [1, 2, 3, 4, 5, 6, 7, 8] as n, i (n)}<path d={slice(i)} style="stroke: var(--g{n})" stroke-width="10" />{/each}
        {:else}<circle cx="56" cy="56" r="48" stroke={frame === 'clock' ? '#fffaf0' : '#d9a62e'} stroke-width="11" />{/if}
        <circle cx="56" cy="56" r="54" stroke={DARK} stroke-width="2" /><circle cx="56" cy="56" r="42.5" stroke={DARK} stroke-width="2" />
        {#if frame === 'clock'}
          {#each ring(12) as a, i (i)}<path d="M{at(43, a)}L{at(i % 3 ? 49 : 53, a)}" stroke={i % 3 ? DARK : '#8c1c2c'} stroke-width={i % 3 ? 2 : 4} />{/each}
        {:else if frame === 'gold'}<circle cx="56" cy="56" r="48.3" stroke="#fff1c2" stroke-width="2.5" stroke-dasharray="3 7" />{/if}
      {/if}
    </svg>
    <Piece {piece} {color} size={Math.round(size * 0.7)} ring />
  </span>
{:else}<Piece {piece} {color} {size} ring />{/if}

<style>
  .framed { position: relative; display: grid; place-items: center; width: var(--s); height: var(--s); line-height: 0; }
  .framed > svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
  .glow { filter: drop-shadow(0 0 2px #fd0274); }
  .framed > :global(:last-child) { position: relative; }
</style>
