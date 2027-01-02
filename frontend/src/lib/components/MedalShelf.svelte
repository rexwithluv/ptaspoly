<script lang="ts">
  /* The showcase of a profile (v3): its three medals on a shelf, all at the same height. What each one is, on touching it. */
  import { nameOf, type Medal as Won } from '$lib/achievements';
  import { t } from '$lib/i18n/index.svelte';
  import Medal from './Medal.svelte';
  import Pips from './Pips.svelte';

  let { medals, onopen }: { medals: Won[]; onopen: (m: Won) => void } = $props();
</script>

<ul style="--n: {medals.length}">
  {#each medals as m, i (i)}
    <li><button type="button" class="plain" aria-haspopup="dialog" onclick={() => onopen(m)}>
      <Medal name={m.key} level={m.level} state="gold" size={78} /><strong>{m.key ? nameOf(m.key) : t('ach.secret')}</strong><Pips level={m.level} of={m.of ?? 1} />
    </button></li>
  {/each}
</ul>

<style>
  ul { position: relative; display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); margin: 12px 0 0; padding: 0; list-style: none; }
  /* the plank, a little over the foot of the medals */
  ul::after { content: ''; position: absolute; inset: 72px 0 auto; height: 11px; box-sizing: border-box; border: 2px solid var(--text); border-radius: 3px; background: var(--accent); pointer-events: none; }
  button { position: relative; display: grid; justify-items: center; align-content: start; gap: 6px; width: 100%; height: 100%; padding: 0 3px 4px; border-radius: var(--radius-sm); color: var(--text); font-weight: 400; line-height: 1.2; text-align: center; overflow-wrap: break-word; hyphens: auto; }
  strong { margin-top: 8px; }
  button:hover strong { text-decoration: underline; }
</style>
