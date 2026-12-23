<script lang="ts">
  import BackLink from '$lib/components/BackLink.svelte';
  import PasswordMeter from '$lib/components/PasswordMeter.svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import { setMe } from '$lib/session.svelte';

  const token = page.url.searchParams.get('token') ?? '';
  let password = $state('');
  let error = $state<string | null>(null);

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    error = null;
    try {
      const r = await api('/auth/reset-password', { method: 'POST', body: { token, password } });
      setMe(r.user);
      goto(`${base}/`);
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
    }
  }
</script>

<div class="narrow stack">
  <BackLink />
  <h1>{t('auth.reset_title')}</h1>
  <form class="card stack" onsubmit={submit}>
    <ErrorBox message={error} />
    <label>{t('profile.new_password')}<input type="password" required minlength="10" autocomplete="new-password" bind:value={password} />
      <span class="muted small">{t('auth.password_hint')}</span><PasswordMeter {password} /></label>
    <button type="submit">{t('common.save')}</button>
  </form>
</div>
