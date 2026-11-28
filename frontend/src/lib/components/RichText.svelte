<script lang="ts">
  import { CHIP_RE } from '$lib/squares';
  import type { Board } from '$lib/types';
  import SquareChip from './SquareChip.svelte';

  /** Text with square mentions (see events.ts) rendered as square chips. */
  let { text, board }: { text: string; board: Board } = $props();
  const parts = $derived.by(() => {
    const out: { text?: string; square?: string }[] = [];
    let last = 0;
    for (const m of text.matchAll(CHIP_RE)) {
      if (m.index! > last) out.push({ text: text.slice(last, m.index) });
      out.push({ square: m[1] });
      last = m.index! + m[0].length;
    }
    if (last < text.length) out.push({ text: text.slice(last) });
    return out;
  });
</script>

{#each parts as part, i (i)}{#if part.square}<SquareChip {board} squareId={part.square} />{:else}{part.text}{/if}{/each}
