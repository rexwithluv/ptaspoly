<script lang="ts">
  import { APP_NAME } from '$lib/brand';
  import BackLink from '$lib/components/BackLink.svelte';
  import PasswordMeter from '$lib/components/PasswordMeter.svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import PasswordField from '$lib/components/PasswordField.svelte';
  import { FormErrors } from '$lib/form-errors.svelte';
  import { nextOf, withNext } from '$lib/next';
  import { t } from '$lib/i18n/index.svelte';
  import { setMe } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';

  const token = page.url.searchParams.get('token') ?? '';
  const next = $derived(nextOf(page.url, base));
  let password = $state('');
  let busy = $state(false);
  /** the link does not work any more: another one, right here */
  let expired = $state(!token);
  const errors = new FormErrors(['password']);
  let formEl = $state<HTMLFormElement | null>(null);

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    if (busy) return;
    busy = true;
    errors.clear();
    try {
      const r = await api('/auth/reset-password', { method: 'POST', body: { token, password } });
      // with two-step verification the inbox is not enough: in through the door, with the code
      if (r.two_factor) { await goto(`${base}${withNext('/login', next)}${next ? '&' : '?'}changed`, { replaceState: true }); return; }
      setMe(r.user);
      toast(t('auth.reset_done'), 'good');
      await goto(next ?? `${base}/`, { replaceState: true });
    } catch (err) {
      if (err instanceof ApiError && err.code === 'invalid_token') expired = true;
      else await errors.show(err, formEl);
    } finally {
      busy = false;
    }
  }
</script>

<svelte:head><title>{t('auth.reset_title')} · {APP_NAME}</title></svelte:head>

<div class="narrow stack">
  <BackLink />
  <h1>{t('auth.reset_title')}</h1>
  {#if expired}
    <div class="card stack">
      <p role="alert">{t('auth.reset_expired')}</p>
      <a class="btn" href="{base}{withNext('/forgot', next)}">{t('auth.reset_another')}</a>
    </div>
  {:else}
  <form class="card stack" onsubmit={submit} bind:this={formEl}>
    <ErrorBox message={errors.top} />
    <PasswordField label={t('profile.new_password')} help={t('auth.password_hint')} error={errors.of('password')}
      required minlength={10} autocomplete="new-password" bind:value={password}>
      {#snippet after()}<PasswordMeter {password} />{/snippet}
    </PasswordField>
    <button type="submit" disabled={busy}>{t('common.save')}</button>
  </form>
  {/if}
</div>
