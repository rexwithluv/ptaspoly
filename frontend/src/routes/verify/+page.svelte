<script lang="ts">
  import { onMount } from 'svelte';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api } from '$lib/api';
  import { t } from '$lib/i18n/index.svelte';
  import { loadMe, session } from '$lib/session.svelte';

  let status = $state<'pending' | 'ok' | 'bad'>('pending');
  onMount(async () => {
    try {
      await api('/auth/verify-email', { method: 'POST', body: { token: page.url.searchParams.get('token') ?? '' } });
      status = 'ok';
      loadMe().catch(() => {});
    } catch {
      status = 'bad';
    }
  });
</script>

<div class="narrow stack">
  <h1>{t('auth.verify_title')}</h1>
  {#if status === 'pending'}<p class="muted">{t('common.loading')}</p>
  {:else if status === 'ok'}<div class="notice">{t('auth.verify_ok')}</div>
  {:else}<div class="error">{t('auth.verify_bad')}</div>{/if}
  <a class="btn" href="{base}/">{t(session.me ? 'welcome.continue' : 'auth.login')}</a>
</div>
