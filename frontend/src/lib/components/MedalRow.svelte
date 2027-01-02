<script lang="ts">
  /* The showcase of a profile (v3): its three medals, whole, and how each one is done or its level. Touching one opens it. */
  import { howOf, nameOf, type Medal as Won } from '$lib/achievements';
  import { t } from '$lib/i18n/index.svelte';
  import Medal from './Medal.svelte';

  let { medals, onopen }: { medals: Won[]; onopen: (m: Won) => void } = $props();
  const line = (m: Won) => (!m.key ? t('showcase.secret') : m.level > 1 ? t('ach.level_short', { n: m.level }) : howOf(m.key).split('. ')[0].replace(/\.$/, ''));
</script>

<ul>
  {#each medals as m, i (i)}
    <li><button type="button" class="plain" aria-haspopup="dialog" onclick={() => onopen(m)}>
      <Medal name={m.key} level={m.level} state="gold" size={72} /><strong>{m.key ? nameOf(m.key) : t('ach.secret')}</strong><span class="small muted">{line(m)}</span>
    </button></li>
  {/each}
</ul>

<style>
  ul { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px 8px; margin: 10px 0 0; padding: 0; list-style: none; }
  button { display: grid; justify-items: center; align-content: start; gap: 5px; width: 100%; height: 100%; border-radius: var(--radius-sm); color: var(--text); font-weight: 400; line-height: 1.2; text-align: center; overflow-wrap: break-word; hyphens: auto; }
  button:hover strong { text-decoration: underline; }
</style>
