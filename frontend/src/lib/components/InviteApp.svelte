<script lang="ts">
  /*
   * Bring somebody to the app. With the registration open, its address is enough and works for
   * everybody; with it closed, a link with a code, for one person.
   */
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import { APP_NAME } from '$lib/brand';
  import { askDoor } from '$lib/door.svelte';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import CopyLink from './CopyLink.svelte';
  import ErrorBox from './ErrorBox.svelte';

  let { label, small = false }: { label: string; small?: boolean } = $props();
  let link = $state<string | null>(null);
  let coded = $state(false);
  let error = $state<string | null>(null);
  let busy = $state(false);

  async function invite() {
    if (busy) return;
    busy = true;
    error = null;
    try {
      coded = !(await askDoor());
      link = coded ? (await api<{ link: string }>('/invitations', { method: 'POST', body: { max_uses: 1, expires_days: 7 } })).link
        : `${page.url.origin}${base}/`;
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
    } finally {
      busy = false;
    }
  }
</script>

<div class="stack">
  <div><button class="secondary" class:small disabled={busy} onclick={invite}>{label}</button></div>
  <ErrorBox message={error} />
  {#if link}
    {#key link}<CopyLink value={link} label={t(coded ? 'admin.link' : 'invite.app_link', { app: APP_NAME })} title={APP_NAME} autocopy />{/key}
    <p class="muted small">{t(coded ? 'invite.code_help' : 'invite.app_help')}</p>
  {/if}
</div>

<style>
  p { margin: 0; }
</style>
