<script lang="ts">
  import { base } from '$app/paths';
  import BackLink from '$lib/components/BackLink.svelte';
  import { api, ApiError } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import { errorMessage, t } from '$lib/i18n/index.svelte';

  let email = $state('');
  let sent = $state(false);
  let error = $state<string | null>(null);

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    error = null;
    try {
      await api('/auth/forgot-password', { method: 'POST', body: { email } });
      sent = true;
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
    }
  }
</script>

<div class="narrow stack">
  <BackLink />
  <h1>{t('auth.forgot_title')}</h1>
  {#if sent}
    <div class="notice">{t('auth.forgot_sent')}</div>
  {:else}
    <form class="card stack" onsubmit={submit}>
      <ErrorBox message={error} />
      <label>{t('auth.email')}<input type="email" required autocomplete="email" bind:value={email} /></label>
      <button type="submit">{t('auth.send_link')}</button>
    </form>
  {/if}
</div>
