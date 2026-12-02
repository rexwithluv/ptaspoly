<script lang="ts">
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import PushSetup from '$lib/components/PushSetup.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { needsInstallForPush } from '$lib/push';
  import { session } from '$lib/session.svelte';

  function done() {
    try { localStorage.setItem('ptaspoly.onboarding', 'done'); } catch { /* ignore */ }
    const next = page.url.searchParams.get('next') ?? '';
    goto(next.startsWith(base + '/') && !next.startsWith('//') ? next : `${base}/`);
  }
</script>

<div class="narrow stack">
  <div class="center">
    <svg width="80" height="80" aria-hidden="true"><use href="#i-logo" /></svg>
    <h1>{t('welcome.title', { g: session.me?.address })}</h1>
    <p>{t('welcome.intro')}</p>
  </div>
  <div class="card stack">
    <h2>{t('welcome.how_title')}</h2>
    <PushSetup />
  </div>
  {#if session.me?.email_available && !session.me.email_verified}
    <p class="muted small">{t('welcome.verify_email')}</p>
  {/if}
  <button class:secondary={!needsInstallForPush()} onclick={done}>
    {needsInstallForPush() ? t(session.me?.email_available ? 'welcome.skip_install' : 'welcome.skip_install_no_email') : t('welcome.continue')}
  </button>
</div>
