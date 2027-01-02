<script lang="ts">
  /* How far a medal with levels goes, in little boxes; out loud, «Nivel 2 de 3». */
  import { t } from '$lib/i18n/index.svelte';
  let { level, of }: { level: number; of: number } = $props();
</script>

{#if of > 1}<span class="pips" aria-hidden="true">{#each { length: of } as _, n (n)}<i class:on={n < level}></i>{/each}</span><span class="vh">{t('ach.level', { n: level, of })}. </span>{/if}

<style>
  .pips { display: flex; gap: 4px; }
  i { width: 18px; height: 7px; border: 1.5px solid var(--text); border-radius: 2px; }
  .on { background: var(--accent); }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
