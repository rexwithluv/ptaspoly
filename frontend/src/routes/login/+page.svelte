<script lang="ts">
  import { onMount } from 'svelte';
  import { APP_NAME } from '$lib/brand';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import { askDoor, door } from '$lib/door.svelte';
  import Field from '$lib/components/Field.svelte';
  import { FormErrors } from '$lib/form-errors.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { setMe } from '$lib/session.svelte';

  let email = $state('');
  let code = $state('');
  let password = $state('');
  const errors = new FormErrors(['email', 'password', 'code']);
  let formEl = $state<HTMLFormElement | null>(null);
  let busy = $state(false);
  /** two-step verification (#129): after the password, a short-lived ticket and a code */
  let ticket = $state<string | null>(null);
  let otp = $state('');
  let otpInput = $state<HTMLInputElement | null>(null);
  $effect(() => { if (ticket) otpInput?.focus(); });

  // «Tengo un código de invitación», on the front page, comes straight to its field
  let codeInput = $state<HTMLInputElement | null>(null);
  onMount(() => { askDoor(); if (page.url.hash === '#code') codeInput?.focus(); });

  function safeNext(): string {
    const next = page.url.searchParams.get('next') ?? '';
    return next.startsWith(base + '/') && !next.startsWith('//') ? next : `${base}/`;
  }

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    busy = true;
    errors.clear();
    try {
      const r = await api('/auth/login', { method: 'POST', body: { email, password } });
      if (r.two_factor) { ticket = r.ticket; otp = ''; return; }
      setMe(r.user);
      goto(safeNext());
    } catch (err) {
      await errors.show(err, formEl);
    } finally {
      busy = false;
    }
  }

  async function submitCode(e: SubmitEvent) {
    e.preventDefault();
    busy = true;
    errors.clear();
    try {
      const r = await api('/auth/login/2fa', { method: 'POST', body: { ticket, code: otp.trim() } });
      setMe(r.user);
      goto(safeNext());
    } catch (err) {
      if (err instanceof ApiError && err.code === 'login_expired') { ticket = null; password = ''; }
      await errors.show(err, formEl);
    } finally {
      busy = false;
    }
  }
</script>

<div class="narrow stack">
  <div class="center">
    <svg width="72" height="72" aria-hidden="true"><use href="#i-logo" /></svg>
    <h1>{APP_NAME}</h1>
    <p class="muted">{t('app.tagline')}</p>
  </div>
  {#if ticket}
    <form class="card stack" onsubmit={submitCode} bind:this={formEl} aria-labelledby="tfa-title">
      <h2 id="tfa-title" class="tfa-title">
        <svg width="22" height="22" aria-hidden="true"><use href="#i-shield" /></svg>{t('tfa.login_title')}
      </h2>
      <p class="muted small">{t('tfa.login_text')}</p>
      <ErrorBox message={errors.top} />
      <Field label={t('tfa.code')} error={errors.of('code')}>
        {#snippet children(a)}<input {...a} bind:this={otpInput} autocomplete="one-time-code" inputmode="text" autocapitalize="none"
          spellcheck="false" maxlength="20" required bind:value={otp} />{/snippet}
      </Field>
      <div class="row actions">
        <button type="submit" disabled={busy || otp.trim().length < 6}>{t('tfa.login_go')}</button>
        <button type="button" class="secondary" onclick={() => { ticket = null; errors.clear(); password = ''; }}>{t('common.back')}</button>
      </div>
    </form>
  {:else}
  <form class="card stack" onsubmit={submit} bind:this={formEl}>
    <ErrorBox message={errors.top} />
    <Field label={t('auth.email')} error={errors.of('email')}>
      {#snippet children(a)}<input {...a} type="email" autocomplete="email" required bind:value={email} />{/snippet}
    </Field>
    <Field label={t('auth.password')} error={errors.of('password')}>
      {#snippet children(a)}<input {...a} type="password" autocomplete="current-password" required bind:value={password} />{/snippet}
    </Field>
    <div class="row actions">
      <button type="submit" disabled={busy}>{t('auth.login')}</button>
      <a href="{base}/forgot" class="small">{t('auth.forgot')}</a>
    </div>
  </form>
  {/if}
  <form class="card stack" onsubmit={(e) => { e.preventDefault(); if (code.trim()) goto(`${base}/invite/${encodeURIComponent(code.trim().toUpperCase())}`); }}>
    <label>{t('login.have_code')}<input bind:this={codeInput} autocomplete="off" autocapitalize="characters" maxlength="32" placeholder={t('login.code')} bind:value={code} /></label>
    <button class="secondary" type="submit" disabled={!code.trim()}>{t('login.use_code')}</button>
  </form>
  <p class="center small">{t(door.open ? 'auth.no_account_yet' : 'auth.no_account')} <a href="{base}/{door.open ? 'register' : 'join'}">{t(door.open ? 'auth.create_account' : 'auth.ask_access')}</a></p>
  <p class="center small"><a href="{base}/hello">{t('front.what', { app: APP_NAME })}</a></p>
</div>

<style>
  .tfa-title { margin: 0; display: flex; align-items: center; gap: 8px; font-size: 1.15rem; }
</style>
