<script lang="ts">
  import { APP_NAME } from '$lib/brand';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import PracticeCard from '$lib/components/PracticeCard.svelte';
  import PushSetup from '$lib/components/PushSetup.svelte';
  import { dayOf, t } from '$lib/i18n/index.svelte';
  import { nextOf, placeOf } from '$lib/next';
  import { needsInstallForPush } from '$lib/push';
  import { session } from '$lib/session.svelte';

  function done() {
    // (home does not put the practice first again)
    try { localStorage.setItem('ptaspoly.onboarding', 'done'); localStorage.setItem('ptaspoly.practice', 'later'); } catch { /* ignore */ }
    goto(next ?? `${base}/`);
  }
  const next = $derived(nextOf(page.url, base));
  /** they came for a game or for a friend: that goes first, and the practice can wait */
  const place = $derived(placeOf(next, base));
</script>

<svelte:head><title>{t('welcome.title', { g: session.me?.address })} · {APP_NAME}</title></svelte:head>

<div class="narrow stack">
  <div class="center">
    <svg width="80" height="80" aria-hidden="true"><use href="#i-logo" /></svg>
    <h1>{t('welcome.title', { g: session.me?.address })}</h1>
    <p>{t('welcome.intro')}</p>
  </div>
  {#if place}<button class="go" onclick={done}>{t(`welcome.to_${place}`)}</button>{/if}
  <PracticeCard onlater={done} />
  <div class="card stack">
    <h2>{t('welcome.how_title')}</h2>
    <PushSetup />
  </div>
  {#if session.me?.email_available && !session.me.email_verified}
    <p class="muted small">{session.me.verify_by ? t('welcome.verify_until', { day: dayOf(session.me.verify_by) }) : t('welcome.verify_email')}</p>
  {/if}
  <!-- an iPhone has to install the app to get notices: what happens if you go on without it -->
  {#if needsInstallForPush()}<button class="secondary" onclick={done}>{t(session.me?.email_available ? 'welcome.skip_install' : 'welcome.skip_install_no_email')}</button>{/if}
</div>

<style>
  .go { width: 100%; }
</style>
