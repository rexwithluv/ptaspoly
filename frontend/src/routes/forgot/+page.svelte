<script lang="ts">
  import { base } from '$app/paths';
  import BackLink from '$lib/components/BackLink.svelte';
  import { api } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Field from '$lib/components/Field.svelte';
  import { FormErrors } from '$lib/form-errors.svelte';
  import { t } from '$lib/i18n/index.svelte';

  let email = $state('');
  let sent = $state(false);
  const errors = new FormErrors(['email']);
  let formEl = $state<HTMLFormElement | null>(null);

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    errors.clear();
    try {
      await api('/auth/forgot-password', { method: 'POST', body: { email } });
      sent = true;
    } catch (err) {
      await errors.show(err, formEl);
    }
  }
</script>

<div class="narrow stack">
  <BackLink />
  <h1>{t('auth.forgot_title')}</h1>
  {#if sent}
    <div class="notice">{t('auth.forgot_sent')}</div>
  {:else}
    <form class="card stack" onsubmit={submit} bind:this={formEl}>
      <ErrorBox message={errors.top} />
      <Field label={t('auth.email')} error={errors.of('email')}>
        {#snippet children(a)}<input {...a} type="email" required autocomplete="email" bind:value={email} />{/snippet}
      </Field>
      <button type="submit">{t('auth.send_link')}</button>
    </form>
  {/if}
</div>
