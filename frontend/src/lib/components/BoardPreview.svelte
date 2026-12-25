<script lang="ts">
  import { loc } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';

  type PreviewSquare = { type: string; group?: string | null; name: Record<string, string> };
  /** Small picture of a board: its squares around the edge, coloured by group. Decorative. */
  let { squares, groups, emblem = null, board }: { squares: PreviewSquare[]; groups: { id: string; color: string }[]; emblem?: string | null; /** its id, for the boards with colours of their own */ board?: string } = $props();
  const side = $derived(squares.length / 4);
  const color = (sq: PreviewSquare) => {
    const i = groups.findIndex((g) => g.id === sq.group);
    return i >= 0 ? `var(--g${i + 1}, ${groups[i].color})` : null;
  };
  function cell(i: number) {
    const n = side;
    if (i < n) return { row: n + 1, col: n + 1 - i };
    if (i < 2 * n) return { row: n + 1 - (i - n), col: 1 };
    if (i < 3 * n) return { row: 1, col: 1 + (i - 2 * n) };
    return { row: 1 + (i - 3 * n), col: n + 1 };
  }
</script>

<div class="mini" data-board={board} style="--n:{side + 1}" aria-hidden="true">
  {#each squares as sq, i (i)}
    {@const c = cell(i)}
    <i style="grid-row:{c.row};grid-column:{c.col};{color(sq) ? `background:${color(sq)}` : ''}" class:corner={i % side === 0} title={loc(sq.name)}></i>
  {/each}
  <!-- the middle of the board, paper like the real one, with the board's emblem -->
  <span class="centre paper" style="grid-row:2 / {side + 1};grid-column:2 / {side + 1}">{#if emblem}<Icon name={emblem} />{/if}</span>
</div>

<style>
  .mini {
    display: grid; grid-template-columns: repeat(var(--n), 1fr); grid-template-rows: repeat(var(--n), 1fr);
    gap: 1px; aspect-ratio: 1; width: 100%; background: var(--board-line); border: 1px solid var(--board-frame); border-radius: 4px; overflow: hidden;
  }
  i { background: var(--sq-bg); }
  i.corner { background: var(--corner-bg); }
  .centre { background: var(--center-bg, var(--surface-2)); display: grid; place-items: center; }
  .centre :global(svg) { width: 55%; height: 55%; }
</style>
