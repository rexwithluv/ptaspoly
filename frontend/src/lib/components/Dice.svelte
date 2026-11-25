<script lang="ts">
  let { roll }: { roll: [number, number] | null } = $props();
  const pips: Record<number, [number, number][]> = {
    1: [[2, 2]], 2: [[1, 1], [3, 3]], 3: [[1, 1], [2, 2], [3, 3]],
    4: [[1, 1], [1, 3], [3, 1], [3, 3]], 5: [[1, 1], [1, 3], [2, 2], [3, 1], [3, 3]],
    6: [[1, 1], [1, 2], [1, 3], [3, 1], [3, 2], [3, 3]]
  };
</script>

{#if roll}
  <div class="dice" aria-label={`${roll[0]} + ${roll[1]}`}>
    {#each roll as value, i (i + '-' + value)}
      <svg viewBox="0 0 40 40" class="die">
        <rect x="2" y="2" width="36" height="36" rx="8" />
        {#each pips[value] ?? [] as [x, y]}<circle cx={x * 10} cy={y * 10} r="3.6" />{/each}
      </svg>
    {/each}
  </div>
{/if}

<style>
  .dice { display: flex; gap: 6px; justify-content: center; }
  .die { width: 34px; height: 34px; animation: pop 0.35s ease; }
  .die rect { fill: #fffaf0; stroke: var(--granite-500); stroke-width: 2; }
  .die circle { fill: var(--granite-900); }
  @keyframes pop { from { transform: rotate(-90deg) scale(0.4); } to { transform: none; } }
</style>
