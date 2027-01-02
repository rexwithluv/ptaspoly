<script lang="ts">
  /* All the achievements of somebody else (v3), by families like yours. The secret ones you do not have yet go together at the end. */
  import { byFamily, nameOf, type Medal as Won } from '$lib/achievements';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from './Icon.svelte';
  import Medal from './Medal.svelte';
  import Pips from './Pips.svelte';
  import Sheet from './Sheet.svelte';

  let { name, medals, onopen, onclose }: { name: string; medals: { count: number; total: number; all: Won[] }; onopen: (m: Won) => void; onclose: () => void } = $props();
  const families = $derived(byFamily(medals.all));
</script>

<Sheet label={t('showcase.of', { name })} {onclose}>
  <div class="head">
    <h2>{t('showcase.of', { name })}</h2>
    <button type="button" class="plain x" aria-label={t('common.close')} onclick={onclose}><Icon name="close" size="1.3em" /></button>
  </div>
  <p class="muted">{t('ach.count', { n: medals.count, of: medals.total })}</p>
  {#each families as f (f.id)}
    <section aria-labelledby="h-of-{f.id}">
      <div class="line"><h3 id="h-of-{f.id}">{t(f.id === 'people' ? 'showcase.people' : `ach.family.${f.id}`)}</h3><span class="muted" aria-hidden="true">{f.known.length + f.unknown}</span><span class="vh">{t('showcase.count', { n: f.known.length + f.unknown })}</span></div>
      {#if f.known.length}
        <ul>
          {#each f.known as m (m.key)}
            <li><button type="button" class="plain one" aria-haspopup="dialog" onclick={() => onopen(m)}>
              <Medal name={m.key} level={m.level} /><strong>{nameOf(m.key)}</strong><Pips level={m.level} of={m.of ?? 1} />
            </button></li>
          {/each}
        </ul>
      {/if}
      {#if f.unknown}
        <div class="unknown"><Medal name={null} /><p><strong>{t('showcase.unknown', { n: f.unknown })}</strong><br /><span class="small muted">{t('showcase.unknown_help')}</span></p></div>
      {/if}
    </section>
  {/each}
</Sheet>

<style>
  .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .head h2, p { margin: 0; }
  .head + p { margin-top: -10px; }
  .x { flex: none; width: 44px; height: 44px; margin: -8px -8px -8px 0; }
  section { margin-top: 8px; }
  .line { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; padding-bottom: 4px; border-bottom: 2px solid var(--text); }
  h3 { margin: 0; font-size: 1.15rem; }
  ul { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px 8px; margin: 14px 0 0; padding: 0; list-style: none; }
  .one { display: grid; justify-items: center; align-content: start; gap: 5px; width: 100%; height: 100%; padding: 4px 0; border-radius: var(--radius-sm); color: var(--text); font-weight: 400; line-height: 1.2; text-align: center; overflow-wrap: break-word; hyphens: auto; }
  .one strong { font-size: 0.98rem; }
  .one:hover strong { text-decoration: underline; }
  .unknown { display: flex; align-items: center; gap: 14px; margin-top: 14px; line-height: 1.3; }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
