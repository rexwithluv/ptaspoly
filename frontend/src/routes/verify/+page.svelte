<script lang="ts">
  import { APP_NAME } from '$lib/brand';
  import { onMount } from 'svelte';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import { loadMe, session } from '$lib/session.svelte';

  let status = $state<'pending' | 'ok' | 'bad'>('pending');
  let said = $state<string | null>(null);
  let busy = $state(false);
  /** the link is old, but the address was confirmed already: nothing to do */
  const already = $derived(status === 'bad' && !!session.me?.email_verified);
  async function another() {
    busy = true;
    try {
      await api('/me/resend-verification', { method: 'POST' });
      said = t('confirm_mail.sent', { email: session.me?.email });
    } catch (e) {
      said = errorMessage(e instanceof ApiError ? e.code : undefined);
    } finally {
      busy = false;
    }
  }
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

<svelte:head><title>{t('auth.verify_title')} · {APP_NAME}</title></svelte:head>

<div class="narrow stack">
  <h1>{t('auth.verify_title')}</h1>
  {#if status === 'pending'}<p class="muted loading">{t('common.loading')}</p>
  {:else if status === 'ok'}<div class="notice" role="status">{t('auth.verify_ok')}</div>
  {:else if already}<div class="notice">{t('auth.verify_already')}</div>
  {:else}
    <div class="error" role="alert">{t(session.me ? 'auth.verify_bad' : 'auth.verify_bad_out')}</div>
    {#if said}<p role="status">{said}</p>{/if}
  {/if}
  <div class="row wrap">
    {#if status === 'bad' && session.me && !already}<button disabled={busy} onclick={another}>{t('auth.verify_another')}</button>{/if}
    <a class="btn" class:secondary={status === 'bad' && session.me && !already} href="{base}/">{t(session.me ? 'notfound.start' : 'auth.login')}</a>
  </div>
</div>
