<script lang="ts">
  let { a }: { a: { level: number; of?: number; key: string | null } } = $props();
</script>
{#if a.key && (a.of ?? 1) > 1}<span class="pips">{#each { length: a.of ?? 1 } as _, n (n)}<i class:on={n < a.level}></i>{/each}</span>{/if}
<style>
  .pips { display: flex; gap: 4px; }
  i { width: 18px; height: 7px; border: 1.5px solid var(--text); border-radius: 2px; }
  .on { background: var(--accent); }
</style>
