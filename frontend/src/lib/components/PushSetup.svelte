<script lang="ts">
  import Icon from '$lib/components/Icon.svelte';
  import { APP_NAME } from '$lib/brand';
  import { onMount } from 'svelte';
  import { api } from '$lib/api';
  import { t } from '$lib/i18n/index.svelte';
  import { currentSubscription, disablePush, enablePush, needsInstallForPush, platform, pushSupported } from '$lib/push';
  import { session } from '$lib/session.svelte';

  let { showInstructions = true }: { showInstructions?: boolean } = $props();
  let status = $state<'unknown' | 'on' | 'off' | 'denied' | 'unsupported' | 'unavailable' | 'needs_install'>('unknown');
  let testSent = $state(false);
  let busy = $state(false);
  const plat = platform();

  async function check() {
    if (!session.me?.push_available) { status = 'unavailable'; return; }
    if (needsInstallForPush()) { status = 'needs_install'; return; }
    if (!pushSupported()) { status = 'unsupported'; return; }
    if (Notification.permission === 'denied') { status = 'denied'; return; }
    status = (await currentSubscription()) ? 'on' : 'off';
  }

  onMount(() => {
    check();
    // unblocked (or blocked) in the browser's settings while this page is open: show it at once (#79)
    let perm: PermissionStatus | null = null;
    navigator.permissions?.query({ name: 'notifications' }).then((p) => { perm = p; p.onchange = () => check(); }).catch(() => {});
    // some browsers do not report it: look again when coming back to the tab
    const back = () => { if (document.visibilityState === 'visible') check(); };
    document.addEventListener('visibilitychange', back);
    return () => { if (perm) perm.onchange = null; document.removeEventListener('visibilitychange', back); };
  });

  async function enable() {
    busy = true;
    try {
      const r = await enablePush();
      status = r === 'enabled' ? 'on' : r;
    } finally {
      busy = false;
    }
  }
  async function disable() {
    await disablePush();
    status = 'off';
  }
  async function test() {
    await api('/push/test', { method: 'POST' });
    testSent = true;
  }
</script>

<div class="stack">
  {#if showInstructions}
    {#if plat === 'ios'}
      {#if status === 'needs_install'}
        <p>{t('welcome.ios_need_install')}</p>
        <ol>
          <li>{t('welcome.ios_step1')}</li>
          <li>{t('welcome.ios_step2')}</li>
          <li>{t('welcome.ios_step3')}</li>
          <li>{t('welcome.ios_step4', { app: APP_NAME })}</li>
        </ol>
        <p class="muted small">{t('welcome.ios_old')}</p>
      {/if}
    {:else if plat === 'android'}
      <p>{t('welcome.android')}</p>
    {:else}
      <p>{t('welcome.desktop')}</p>
    {/if}
  {/if}

  {#if status === 'off'}
    <button onclick={enable} disabled={busy}><Icon name="bell" /> {t('welcome.enable_push')}</button>
  {:else if status === 'on'}
    <div class="notice"><Icon name="check" /> {t('welcome.push_on')}</div>
    <div class="row">
      <button class="secondary small" onclick={test}>{t('welcome.test_push')}</button>
      <button class="quiet danger small" onclick={disable}><Icon name="alert" />{t('welcome.disable_push')}</button>
    </div>
    {#if testSent}<p class="muted small">{t('welcome.test_sent')}</p>{/if}
  {:else if status === 'denied'}
    <div class="error">{t('welcome.push_denied')}</div>
    <p class="small">{t(`welcome.unblock_${plat === 'ios' ? 'ios' : plat === 'android' ? 'android' : 'desktop'}`, { app: APP_NAME })}</p>
  {:else if status === 'unsupported'}
    <p class="muted">{t(session.me?.email_available ? 'welcome.push_unsupported' : 'welcome.push_unsupported_no_email')}</p>
  {:else if status === 'unavailable'}
    <p class="muted">{t(session.me?.email_available ? 'welcome.push_unavailable' : 'welcome.push_unavailable_no_email')}</p>
  {/if}
</div>
