<script lang="ts">
  import { onMount } from 'svelte';
  import { t } from '$lib/i18n/index.svelte';

  /*
   * A new version was deployed while the app was open: the new service worker takes over at
   * once (skipWaiting + clients.claim), but this page still runs the old code. Offer a reload
   * instead of letting old and new mix (issue #56).
   */
  let ready = $state(false);

  onMount(() => {
    if (!('serviceWorker' in navigator)) return;
    const hadController = !!navigator.serviceWorker.controller; // the very first install is not an update
    const onChange = () => { if (hadController) ready = true; };
    navigator.serviceWorker.addEventListener('controllerchange', onChange);
    return () => navigator.serviceWorker.removeEventListener('controllerchange', onChange);
  });
</script>

{#if ready}
  <div class="update" role="status">
    <span>{t('update.text')}</span>
    <button class="small" onclick={() => location.reload()}>{t('update.reload')}</button>
  </div>
{/if}

<style>
  .update {
    position: fixed; z-index: 70; left: 50%; transform: translateX(-50%);
    bottom: calc(16px + env(safe-area-inset-bottom)); width: min(440px, calc(100% - 32px));
    display: flex; gap: 12px; align-items: center; justify-content: space-between;
    background: var(--text); color: var(--bg); padding: 10px 12px 10px 16px; border-radius: var(--radius); box-shadow: var(--shadow);
    font-weight: 700;
  }
</style>
