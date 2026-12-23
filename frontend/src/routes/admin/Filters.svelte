<script lang="ts" generics="K extends string">
  /* The filters of a list, with how many there are of each. One row that slides on a phone. */
  let { label, items, value, onpick }: {
    label: string; items: { key: K; text: string; count?: number; alert?: boolean }[]; value: K; onpick: (key: K) => void;
  } = $props();

  // the chosen one stays in sight in its row, also when arriving from a link
  let row = $state<HTMLElement>();
  $effect(() => {
    const el = row?.querySelector<HTMLElement>(`[data-key="${value}"]`);
    if (row && el) row.scrollLeft = Math.max(0, el.offsetLeft - row.offsetLeft - (row.clientWidth - el.offsetWidth) / 2);
  });
</script>

<div class="filters" role="group" aria-label={label} data-slides bind:this={row}>
  {#each items as f (f.key)}
    <button aria-pressed={value === f.key} class="choice" class:on={value === f.key} data-key={f.key} onclick={() => onpick(f.key)}>
      {f.text}{#if f.count !== undefined}{' '}<span class="count" class:alert={f.alert}>{f.count}</span>{/if}
    </button>
  {/each}
</div>

<style>
  /* the look is in app.css (.choice); here only the size and the row */
  .filters { display: flex; flex-wrap: wrap; gap: 10px 8px; }
  .filters button { min-height: 44px; padding: 6px 14px; white-space: nowrap; }
  .count { font-variant-numeric: tabular-nums; opacity: .8; }
  .count.alert { color: var(--bad); font-weight: 700; opacity: 1; }
  .on .count.alert { color: inherit; }
  /* to the edges of the card, with room for the tick on the corner */
  @media (max-width: 680px) {
    .filters { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; margin: -6px -16px 0; padding: 10px 16px 4px; }
    .filters::-webkit-scrollbar { display: none; }
    .filters button { flex: none; }
  }
</style>
