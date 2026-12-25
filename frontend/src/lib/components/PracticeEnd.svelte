<script lang="ts">
  /* The end of the practice game (v3): how it went and where to go next. */
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { api, ApiError } from '$lib/api';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import type { Outcome } from '$lib/practice';
  import { toast } from '$lib/toast.svelte';
  import type { Game } from '$lib/types';

  let { how }: { how: Outcome } = $props();
  let busy = $state(false);
  async function again() {
    if (busy) return;
    busy = true;
    try {
      const g = await api<Game>('/games/practice', { method: 'POST' });
      await goto(`${base}/games/${g.id}`);
    } catch (err) {
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
      busy = false;
    }
  }
</script>

<section class="card end" aria-labelledby="h-end">
  <h2 id="h-end"><Icon name="trophy" size="26px" />{t('practice.done')}</h2>
  <p>{how.place === null ? t('practice.done_broke') : t('practice.done_place', { place: how.place, n: how.worth })}</p>
  <p>{t('practice.done_people')}</p>
  <a class="btn" href="{base}/games/new">{t('new.create')}</a>
  <a class="btn secondary" href="{base}/games/public">{t('public.title')}</a>
  <button class="small quiet" disabled={busy} onclick={again}>{t('practice.again')}</button>
</section>

<style>
  .end { display: grid; gap: 10px; border-color: var(--accent); }
  h2 { display: flex; align-items: center; gap: 10px; margin: 0; }
  p { margin: 0; }
  .end > .btn { margin: 0; justify-content: center; text-align: center; }
  .end > button { justify-self: start; margin: 0; }
</style>
