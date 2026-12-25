<script lang="ts">
  import BackLink from '$lib/components/BackLink.svelte';
  import PasswordMeter from '$lib/components/PasswordMeter.svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Field from '$lib/components/Field.svelte';
  import { FormErrors } from '$lib/form-errors.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { setMe } from '$lib/session.svelte';

  const token = page.url.searchParams.get('token') ?? '';
  let password = $state('');
  const errors = new FormErrors(['password']);
  let formEl = $state<HTMLFormElement | null>(null);

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    errors.clear();
    try {
      const r = await api('/auth/reset-password', { method: 'POST', body: { token, password } });
      setMe(r.user);
      goto(`${base}/`);
    } catch (err) {
      await errors.show(err, formEl);
    }
  }
</script>

<div class="narrow stack">
  <BackLink />
  <h1>{t('auth.reset_title')}</h1>
  <form class="card stack" onsubmit={submit} bind:this={formEl}>
    <ErrorBox message={errors.top} />
    <Field label={t('profile.new_password')} help={t('auth.password_hint')} error={errors.of('password')}>
      {#snippet children(a)}<input {...a} type="password" required minlength="10" autocomplete="new-password" bind:value={password} />{/snippet}
      {#snippet after()}<PasswordMeter {password} />{/snippet}
    </Field>
    <button type="submit">{t('common.save')}</button>
  </form>
</div>
