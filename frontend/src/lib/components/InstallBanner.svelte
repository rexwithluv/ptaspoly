<script lang="ts">
  import { onMount } from 'svelte';
  import { APP_NAME } from '$lib/brand';
  import { t } from '$lib/i18n/index.svelte';
  import { isStandalone, platform } from '$lib/push';

  /*
   * On a phone, while the app is not installed: suggest adding it to the home screen and say how
   * (issue #56). Android offers a real "Install" button when the browser allows it; iPhone shows
   * the Share → "Add to Home Screen" steps. Closing it hides it for 30 days.
   */
  const KEY = 'ptaspoly.install-dismissed';
  const QUIET_DAYS = 30;
  type InstallPrompt = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> };

  let show = $state(false);
  let os = $state<'ios' | 'android' | 'desktop'>('desktop');
  let installPrompt = $state<InstallPrompt | null>(null);

  onMount(() => {
    os = platform();
    let dismissed = 0;
    try { dismissed = Number(localStorage.getItem(KEY) || 0); } catch { /* ignore */ }
    show = os !== 'desktop' && !isStandalone() && Date.now() - dismissed > QUIET_DAYS * 86400_000;
    const onPrompt = (e: Event) => { e.preventDefault(); installPrompt = e as InstallPrompt; };
    const onInstalled = () => (show = false);
    window.addEventListener('beforeinstallprompt', onPrompt);
    window.addEventListener('appinstalled', onInstalled);
    return () => {
      window.removeEventListener('beforeinstallprompt', onPrompt);
      window.removeEventListener('appinstalled', onInstalled);
    };
  });

  function later() {
    show = false;
    try { localStorage.setItem(KEY, String(Date.now())); } catch { /* ignore */ }
  }

  async function install() {
    if (!installPrompt) return;
    await installPrompt.prompt();
    const { outcome } = await installPrompt.userChoice;
    installPrompt = null;
    if (outcome === 'accepted') show = false;
  }
</script>

{#if show}
  <aside class="install card stack" aria-label={t('install.title', { app: APP_NAME })}>
    <div class="row head">
      <svg width="28" height="28" aria-hidden="true"><use href="#i-logo" /></svg>
      <strong class="grow">{t('install.title', { app: APP_NAME })}</strong>
    </div>
    <p class="small">{t('install.why')}</p>
    {#if os === 'ios'}
      <ol class="small">
        <li>{t('welcome.ios_step2')}</li>
        <li>{t('welcome.ios_step3')}</li>
      </ol>
    {:else if !installPrompt}
      <p class="small">{t('install.android_menu')}</p>
    {/if}
    <div class="row">
      {#if installPrompt}<button class="small" onclick={install}>{t('install.button')}</button>{/if}
      <button class="secondary small" onclick={later}>{t('install.later')}</button>
    </div>
  </aside>
{/if}

<style>
  .install { max-width: 960px; margin: 12px auto 0; width: calc(100% - 32px); padding: 12px 14px; }
  .head { gap: 10px; }
  .grow { flex: 1; }
  ol { margin: 0; padding-left: 1.3em; }
</style>
