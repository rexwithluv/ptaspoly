<script lang="ts">
  /* Choosing the three medals of your showcase (v3). */
  import { nameOf, type Medal as Won } from '$lib/achievements';
  import { api, ApiError } from '$lib/api';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import { setMe, type Me } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';
  import Icon from './Icon.svelte';
  import Medal from './Medal.svelte';
  import Sheet from './Sheet.svelte';

  const MOST = 3; // SHOWCASE in backend services/achievements.py
  let { medals, onsaved, onclose }: { medals: { showcase: Won[]; all: Won[] }; onsaved: (showcase: Won[]) => void; onclose: () => void } = $props();
  const mine = $derived(medals.all.filter((m): m is Won & { key: string } => m.key !== null)); // your own secrets do have a name
  // svelte-ignore state_referenced_locally
  let chosen = $state(medals.showcase.map((m) => m.key).filter((k): k is string => k !== null));
  let busy = $state(false);
  const toggle = (key: string, on: boolean) => (chosen = on ? [...chosen, key] : chosen.filter((k) => k !== key));

  async function save() {
    busy = true;
    try {
      setMe(await api<Me>('/me', { method: 'PATCH', body: { showcase: chosen } }));
      onsaved(chosen.map((k) => mine.find((m) => m.key === k)!));
      toast(t('profile.saved'), 'good');
      onclose();
    } catch (err) {
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
    } finally {
      busy = false;
    }
  }
</script>

<Sheet label={t('showcase.choose')} {onclose}>
  <div class="head">
    <h2>{t('showcase.choose')}</h2>
    <button type="button" class="plain x" aria-label={t('common.close')} onclick={onclose}><Icon name="close" size="1.3em" /></button>
  </div>
  <p>{t('showcase.choose_help')} <strong role="status">{t('showcase.chosen', { n: chosen.length })}</strong></p>
  <div class="grid">
    {#each mine as m (m.key)}
      {@const on = chosen.includes(m.key)}
      <label class="choice one" class:on class:full={!on && chosen.length >= MOST}>
        <input type="checkbox" checked={on} disabled={!on && chosen.length >= MOST} onchange={(e) => toggle(m.key, e.currentTarget.checked)} />
        <Medal name={m.key} level={m.level} state={on ? 'gold' : 'done'} size={58} /><span>{nameOf(m.key)}</span>
      </label>
    {/each}
  </div>
  <div class="foot"><button type="button" disabled={busy || !chosen.length} onclick={save}>{t('common.save')}</button></div>
</Sheet>

<style>
  .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .head h2, p { margin: 0; }
  .x { flex: none; width: 44px; height: 44px; margin: -8px -8px -8px 0; }
  .grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px 10px; }
  .one { display: grid; justify-items: center; align-content: start; gap: 6px; padding: 10px 4px; text-align: center; line-height: 1.2; cursor: pointer; overflow-wrap: break-word; hyphens: auto; }
  .full { cursor: default; }
  /* saving is always at hand, however many there are */
  .foot { position: sticky; bottom: calc(-16px - env(safe-area-inset-bottom)); padding: 10px 0 calc(12px + env(safe-area-inset-bottom)); background: var(--surface-2); }
  .foot button { width: 100%; min-height: 52px; }
</style>
