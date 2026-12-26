<script lang="ts">
  import { onMount } from 'svelte';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api } from '$lib/api';
  import { APP_NAME } from '$lib/brand';
  import { t } from '$lib/i18n/index.svelte';

  /* The link in the waiting list e-mail (#27): the request reaches the administration only now. */
  let status = $state<'pending' | 'ok' | 'bad'>('pending');
  onMount(async () => {
    try {
      await api('/access-requests/confirm', { method: 'POST', body: { token: page.url.searchParams.get('token') ?? '' } });
      status = 'ok';
    } catch {
      status = 'bad';
    }
  });
</script>

<svelte:head><title>{t('join.confirm_title')} · {APP_NAME}</title></svelte:head>

<div class="narrow stack">
  <h1>{t('join.confirm_title')}</h1>
  {#if status === 'pending'}<p class="muted loading">{t('common.loading')}</p>
  {:else if status === 'ok'}<div class="notice" role="status">{t('join.confirm_ok')}</div>
  {:else}<div class="error" role="alert">{t('join.confirm_bad')}</div>{/if}
  <a class="btn secondary" href="{base}/login">{t('join.to_start')}</a>
</div>
