<script lang="ts">
  import { loc, t } from '$lib/i18n/index.svelte';
  import { groupColor, squareOpener } from '$lib/squares';
  import type { Board } from '$lib/types';

  /** A square mentioned in a text: a tiny title-deed card that opens the square when tapped. */
  let { board, squareId }: { board: Board; squareId: string } = $props();
  const square = $derived(board.squares.find((s) => s.id === squareId));
  const color = $derived(square?.group ? groupColor(board, square.group) : 'var(--line)');
  const open = squareOpener();
</script>

{#if square}
  {#if open}
    <button type="button" class="chip" style="--chip:{color}" onclick={() => open(square.id)} title={t('chip.open', { sq: loc(square.name) })}>{loc(square.name)}</button>
  {:else}
    <span class="chip" style="--chip:{color}">{loc(square.name)}</span>
  {/if}
{:else}
  <span>{squareId}</span>
{/if}

<style>
  .chip {
    display: inline-block; vertical-align: baseline; margin: 0 1px; padding: 1px 6px 1px;
    font: inherit; font-size: 0.92em; font-weight: 700; line-height: 1.3; color: var(--text);
    background: var(--surface); border: 1px solid var(--line); border-top: 4px solid var(--chip);
    border-radius: 4px; box-shadow: 0 1px 0 rgb(0 0 0 / 0.08); white-space: nowrap; min-height: 0;
  }
  button.chip { cursor: pointer; }
  button.chip:hover { background: var(--surface-2); }
  /* bigger tap target without changing the look */
  button.chip { position: relative; }
  button.chip::after { content: ''; position: absolute; inset: -8px -2px; }
</style>
