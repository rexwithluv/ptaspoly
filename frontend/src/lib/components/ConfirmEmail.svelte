<script lang="ts">
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { api, ApiError } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Field from '$lib/components/Field.svelte';
  import { FormErrors } from '$lib/form-errors.svelte';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { loadMe, session, setMe } from '$lib/session.svelte';

  /**
   * The days to confirm the address are over (v3): the way back to the games. The server answers nothing
   * else meanwhile. Opening the link on another device is enough: coming back here notices by itself.
   */
  let { onlogout }: { onlogout: () => void } = $props();
  let busy = $state(false);
  let note = $state<{ text: string; bad?: boolean } | null>(null);
  let open = $state<'email' | 'delete' | null>(null);
  let em = $state({ new_email: '', current_password: '' });
  let password = $state('');
  let form = $state<HTMLFormElement | null>(null);
  const mail = new FormErrors(['new_email', 'current_password'], { email: 'new_email' });
  const erase = new FormErrors(['password'], { current_password: 'password' });

  async function run(what: () => Promise<void>, failed: (e: unknown) => void = (e) => (note = { text: errorMessage(e instanceof ApiError ? e.code : undefined), bad: true })) {
    busy = true;
    note = null;
    try { await what(); } catch (e) { failed(e); } finally { busy = false; }
  }
  const resend = () => run(async () => {
    await api('/me/resend-verification', { method: 'POST' });
    note = { text: t('confirm_mail.sent', { email: session.me?.email }) };
  });
  const check = () => run(async () => {
    if ((await loadMe())?.must_verify) note = { text: t('confirm_mail.not_yet'), bad: true };
  });
  const change = (e: SubmitEvent) => {
    e.preventDefault();
    mail.clear();
    return run(async () => {
      await api('/me/email', { method: 'PUT', body: em });
      await loadMe();
      open = null;
      em = { new_email: '', current_password: '' };
      note = { text: t('confirm_mail.sent', { email: session.me?.email }) };
    }, (err) => mail.show(err, form));
  };
  const remove = async (e: SubmitEvent) => {
    e.preventDefault();
    erase.clear();
    if (!(await askConfirm({ title: t('profile.delete'), body: t('profile.delete_help'), confirm: t('profile.delete'), danger: true }))) return;
    await run(async () => {
      await api('/me', { method: 'DELETE', body: { password } });
      setMe(null);
      goto(`${base}/hello`);
    }, (err) => erase.show(err, form));
  };
</script>

<svelte:window onfocus={() => { if (!busy) loadMe().catch(() => {}); }} />

<div class="narrow stack">
  <div class="card confirm">
    <div class="center"><Icon name="mail" size="64px" /><h1>{t('confirm_mail.title')}</h1></div>
    <p>{t('confirm_mail.text')} <strong class="address">{session.me?.email}</strong></p>
    <p class="muted small">{t('confirm_mail.games')}</p>
    <div role="status" class:empty={!note || note.bad}>{#if note && !note.bad}<div class="notice">{note.text}</div>{/if}</div>
    {#if note?.bad}<ErrorBox message={note.text} />{/if}
    <button disabled={busy} onclick={resend}>{t('confirm_mail.resend')}</button>
    <button class="secondary" disabled={busy} onclick={check}>{t('confirm_mail.done')}</button>
    <button class="secondary" aria-expanded={open === 'email'} onclick={() => (open = open === 'email' ? null : 'email')}>{t('confirm_mail.change')}</button>
    {#if open === 'email'}
      <form class="stack" onsubmit={change} bind:this={form}>
        <ErrorBox message={mail.top} />
        <Field label={t('profile.new_email')} error={mail.of('new_email')}>
          {#snippet children(a)}<input {...a} type="email" required maxlength="254" autocomplete="email" bind:value={em.new_email} />{/snippet}
        </Field>
        <Field label={t('profile.current_password')} error={mail.of('current_password')}>
          {#snippet children(a)}<input {...a} type="password" required autocomplete="current-password" bind:value={em.current_password} />{/snippet}
        </Field>
        <button disabled={busy}>{t('confirm_mail.save')}</button>
      </form>
    {/if}
  </div>
  <div class="row out">
    <button class="quiet small" onclick={onlogout}>{t('nav.logout')}</button>
    <button class="quiet danger small" aria-expanded={open === 'delete'} onclick={() => (open = open === 'delete' ? null : 'delete')}><Icon name="alert" />{t('profile.delete')}</button>
  </div>
  {#if open === 'delete'}
    <form class="card stack" onsubmit={remove} bind:this={form}>
      <p class="muted small">{t('profile.delete_help')}</p>
      <ErrorBox message={erase.top} />
      <Field label={t('profile.current_password')} error={erase.of('password')}>
        {#snippet children(a)}<input {...a} type="password" required autocomplete="current-password" bind:value={password} />{/snippet}
      </Field>
      <button class="quiet danger" disabled={busy || !password}><Icon name="alert" />{t('profile.delete')}</button>
    </form>
  {/if}
</div>

<style>
  h1, p { margin: 0; }
  .center { display: grid; justify-items: center; gap: 8px; }
  .confirm { display: grid; gap: 14px; }
  .confirm > button { width: 100%; }
  .confirm form { padding-top: 4px; }
  .empty { margin-bottom: -14px; } /* it stays in the page to be read out, without taking room */
  .address { overflow-wrap: anywhere; }
  .out { justify-content: center; flex-wrap: wrap; }
</style>
