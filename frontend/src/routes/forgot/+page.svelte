<script lang="ts">
  import { APP_NAME } from '$lib/brand';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import BackLink from '$lib/components/BackLink.svelte';
  import { api } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Field from '$lib/components/Field.svelte';
  import { typed } from '$lib/door.svelte';
  import { FormErrors } from '$lib/form-errors.svelte';
  import { nextOf, withNext } from '$lib/next';
  import { t } from '$lib/i18n/index.svelte';

  const next = $derived(nextOf(page.url, base));
  let busy = $state(false);
  let sent = $state(false);
  const errors = new FormErrors(['email']);
  let formEl = $state<HTMLFormElement | null>(null);

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    if (busy) return;
    busy = true;
    errors.clear();
    try {
      await api('/auth/forgot-password', { method: 'POST', body: { email: typed.email, next } });
      sent = true;
    } catch (err) {
      await errors.show(err, formEl);
    } finally {
      busy = false;
    }
  }
</script>

<svelte:head><title>{t('auth.forgot_title')} · {APP_NAME}</title></svelte:head>

<div class="narrow stack">
  <BackLink />
  <h1>{t('auth.forgot_title')}</h1>
  {#if sent}
    <div class="notice" role="status">{t('auth.forgot_sent')}</div>
    <a class="btn" href="{base}{withNext('/login', next)}">{t('auth.back_to_login')}</a>
    <button class="secondary" onclick={() => (sent = false)}>{t('auth.forgot_again')}</button>
  {:else}
    <form class="card stack" onsubmit={submit} bind:this={formEl}>
      <ErrorBox message={errors.top} />
      <Field label={t('auth.email')} error={errors.of('email')}>
        {#snippet children(a)}<input {...a} type="email" required autocomplete="email" bind:value={typed.email} />{/snippet}
      </Field>
      <button type="submit" disabled={busy}>{t('auth.send_link')}</button>
    </form>
  {/if}
</div>
