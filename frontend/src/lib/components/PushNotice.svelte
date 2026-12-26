<script lang="ts">
  import { onMount } from 'svelte';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { enablePush, needsInstallForPush, pushSupported } from '$lib/push';
  import { session } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';

  /** On a device where nobody has answered yet: turn the notices on, or not. Asked once. */
  const KEY = 'ptaspoly.onboarding'; // the welcome asks the same, and leaves it answered
  let show = $state(false);
  let busy = $state(false);

  onMount(() => {
    let answered = false;
    try { answered = localStorage.getItem(KEY) === 'done'; } catch { /* ask */ }
    show = !answered && !!session.me?.push_available && pushSupported() && !needsInstallForPush() && Notification.permission === 'default';
  });
  function close() {
    show = false;
    try { localStorage.setItem(KEY, 'done'); } catch { /* asked again next time */ }
  }
  async function enable() {
    busy = true;
    try {
      const r = await enablePush();
      if (r === 'enabled') toast(t('welcome.push_on'), 'good');
      else toast(t(r === 'denied' ? 'welcome.push_denied' : 'push.failed'), 'error');
      close();
    } catch {
      toast(t('push.failed'), 'error');
    } finally {
      busy = false;
    }
  }
</script>

{#if show}
  <aside class="card" aria-labelledby="h-push">
    <Icon name="bell" size="26px" />
    <div>
      <h2 id="h-push">{t('push.new_device')}</h2>
      <p class="small">{t('push.new_device_text')}</p>
    </div>
    <span class="row"><button class="small" disabled={busy} onclick={enable}>{t('welcome.enable_push')}</button>
      <button class="secondary small" onclick={close}>{t('install.later')}</button></span>
  </aside>
{/if}

<style>
  aside { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; max-width: 960px; margin: 12px auto 0; width: calc(100% - 32px); padding: 12px 14px; }
  div { flex: 1 1 15rem; }
  h2, p { margin: 0; }
  h2 { font-size: 1.05rem; }
</style>
