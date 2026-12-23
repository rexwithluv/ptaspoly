<script lang="ts">
  /* A small picture of each way to see your properties (Ajustes, #184). Only a picture: aria-hidden. */
  import type { PropsView } from '$lib/propsview';
  let { kind }: { kind: PropsView } = $props();
</script>

<span class="mini {kind}" aria-hidden="true">
  {#if kind === 'list'}
    {#each [1, 2, 5] as g (g)}<span class="row"><i style="--c:var(--g{g})"></i><span class="line"></span></span>{/each}
  {:else if kind === 'table'}
    {#each [1, 2, 5] as g (g)}<span class="pile" style="--c:var(--g{g})"><span class="deedlet back paper"></span><span class="deedlet paper"><i></i></span></span>{/each}
  {:else}
    {#each kind === 'deeds' ? [1, 1, 0] : [1, 2, 5] as g, n (n)}
      <span class="deedlet" class:paper={g} class:gap={!g} style="--c:var(--g{g})">{#if g}<i></i><span class="line"></span>{#if kind === 'cards'}<span class="act"></span>{/if}{/if}</span>
    {/each}
  {/if}
</span>

<style>
  .mini { display: flex; gap: 6px; width: 100%; height: 76px; padding: 8px; justify-content: center; border: 1.5px solid var(--line); border-radius: var(--radius-sm); background: var(--surface); pointer-events: none; overflow: hidden; }
  .list { flex-direction: column; justify-content: space-evenly; }
  .row { display: flex; align-items: center; gap: 6px; }
  .row i { width: 10px; height: 10px; border-radius: 3px; background: var(--c); }
  .line { height: 6px; width: 60%; border-radius: 3px; background: var(--control); }
  .deedlet { flex: 1; max-width: 48px; display: flex; flex-direction: column; align-items: center; gap: 6px; border: 1.5px solid var(--text); border-radius: 5px; background: var(--sq-bg); overflow: hidden; }
  .deedlet i { width: 100%; height: 14px; background: var(--c); border-bottom: 1.5px solid var(--text); }
  .deedlet.gap { border-style: dashed; border-color: var(--control); background: none; }
  .act { width: 70%; height: 10px; margin-top: auto; margin-bottom: 5px; border-radius: 3px; background: var(--accent); }
  .pile { position: relative; flex: 1; max-width: 48px; }
  .pile .deedlet { position: absolute; inset: 7px 0 0 5px; max-width: none; }
  .pile .back { inset: 0 5px 12px 0; background: var(--c); }
</style>
