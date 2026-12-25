<script lang="ts">
  /*
   * Two-step verification (#129), in Settings → Security. Switched on in three steps: your password,
   * scanning the code with an authenticator app (or typing the key), and a code from the app. Then
   * the recovery codes, shown once. Mandatory for the administration; optional for everybody else.
   */
  import qrcode from 'qrcode-generator';
  import { onMount, tick } from 'svelte';
  import { api } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Field from '$lib/components/Field.svelte';
  import { FormErrors } from '$lib/form-errors.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { session, setMe } from '$lib/session.svelte';

  type Status = { available: boolean; enabled: boolean; recovery_left: number };
  let status = $state<Status | null>(null);
  let step = $state<'idle' | 'scan' | 'codes'>('idle');
  let password = $state('');
  let code = $state('');
  let secret = $state('');
  let uri = $state('');
  let codes = $state<string[]>([]);
  const errors = new FormErrors(['password', 'code'], { current_password: 'password' });
  let root = $state<HTMLElement | null>(null);
  let busy = $state(false);
  let copied = $state(false);
  let heading = $state<HTMLElement | null>(null);

  onMount(async () => { status = await api<Status>('/me/2fa'); });

  /** the QR as one SVG path: dark squares on a light card, whatever the theme, so every camera reads it */
  const qr = $derived.by(() => {
    if (!uri) return null;
    const q = qrcode(0, 'M');
    q.addData(uri);
    q.make();
    const n = q.getModuleCount();
    let d = '';
    for (let r = 0; r < n; r++) for (let c = 0; c < n; c++) if (q.isDark(r, c)) d += `M${c + 4} ${r + 4}h1v1h-1z`;
    return { size: n + 8, d };
  });
  /** the key in groups of four, easier to type; a group never breaks across lines */
  const groups = $derived(secret.match(/.{1,4}/g) ?? []);

  async function run(fn: () => Promise<void>) {
    busy = true; errors.clear();
    try { await fn(); }
    catch (err) { await errors.show(err, root); }
    finally { busy = false; }
  }
  async function focusHeading() { await tick(); heading?.focus(); }

  const start = () => run(async () => {
    const r = await api('/me/2fa/setup', { method: 'POST', body: { password } });
    secret = r.secret; uri = r.uri; password = ''; code = ''; step = 'scan';
    focusHeading();
  });
  const confirm = () => run(async () => {
    const r = await api('/me/2fa/enable', { method: 'POST', body: { code: code.trim() } });
    codes = r.recovery_codes; secret = ''; uri = ''; code = ''; step = 'codes';
    status = await api<Status>('/me/2fa');
    setMe(await api('/me'));
    focusHeading();
  });
  const newCodes = () => run(async () => {
    const r = await api('/me/2fa/recovery-codes', { method: 'POST', body: { password, code: code.trim() } });
    codes = r.recovery_codes; password = ''; code = ''; step = 'codes';
    status = await api<Status>('/me/2fa');
    focusHeading();
  });
  const turnOff = () => run(async () => {
    if (!(await askConfirm({ title: t('tfa.off_title'), danger: true, confirm: t('tfa.turn_off'),
      body: session.me?.is_admin ? t('tfa.off_confirm_admin') : t('tfa.off_confirm') }))) return;
    await api('/me/2fa/disable', { method: 'POST', body: { password, code: code.trim() } });
    password = ''; code = '';
    status = await api<Status>('/me/2fa');
    setMe(await api('/me'));
  });
  async function copyCodes() {
    try { await navigator.clipboard.writeText(codes.join('\n')); copied = true; } catch { copied = false; }
  }
  function done() { codes = []; copied = false; step = 'idle'; }
  function cancel() { secret = ''; uri = ''; code = ''; step = 'idle'; errors.clear(); }
</script>

{#if status?.available}
  <div class="tfa stack" bind:this={root}>
    <h3 id="tfa-heading" class="title" tabindex="-1" bind:this={heading}>
      <svg width="22" height="22" aria-hidden="true"><use href="#i-shield" /></svg>{t('tfa.title')}
      {#if status.enabled}<span class="badge">{t('tfa.on')}</span>{:else}<span class="badge">{t('tfa.off')}</span>{/if}
    </h3>
    <ErrorBox message={errors.top} />

    {#if step === 'codes'}
      <p>{t('tfa.codes_text')}</p>
      <ol class="codes" aria-label={t('tfa.codes_title')}>
        {#each codes as c (c)}<li><code>{c}</code></li>{/each}
      </ol>
      <div class="row">
        <button class="secondary" onclick={copyCodes}>{copied ? t('tfa.copied') : t('tfa.copy')}</button>
        <button onclick={done}>{t('tfa.saved_them')}</button>
      </div>
    {:else if step === 'scan'}
      <ol class="steps">
        <li>{t('tfa.step_scan')}</li>
        <li>{t('tfa.step_code')}</li>
      </ol>
      {#if qr}
        <div class="qr">
          <svg viewBox="0 0 {qr.size} {qr.size}" width="200" height="200" role="img" aria-label={t('tfa.qr_label')} shape-rendering="crispEdges">
            <rect width={qr.size} height={qr.size} fill="#fff" /><path d={qr.d} fill="#000" />
          </svg>
        </div>
      {/if}
      <p class="small">{t('tfa.key_text')}</p>
      <code class="key">{#each groups as g, i (i)}<span>{g}</span>{' '}{/each}</code>
      <form class="stack" onsubmit={(e) => { e.preventDefault(); confirm(); }}>
        <Field label={t('tfa.code')} error={errors.of('code')}>
          {#snippet children(a)}<input {...a} autocomplete="one-time-code" inputmode="numeric" maxlength="7" required bind:value={code} />{/snippet}
        </Field>
        <div class="row">
          <button type="submit" disabled={busy || code.replace(/\s/g, '').length !== 6}>{t('tfa.turn_on')}</button>
          <button type="button" class="secondary" onclick={cancel}>{t('common.cancel')}</button>
        </div>
      </form>
    {:else if status.enabled}
      <p class="small">{t('tfa.on_text', { n: status.recovery_left })}</p>
      <form class="stack" onsubmit={(e) => e.preventDefault()}>
        <p class="muted small">{t('tfa.manage_text')}</p>
        <div class="two">
          <Field label={t('profile.current_password')} error={errors.of('password')}>
            {#snippet children(a)}<input {...a} type="password" autocomplete="current-password" bind:value={password} />{/snippet}
          </Field>
          <Field label={t('tfa.code_or_recovery')} error={errors.of('code')}>
            {#snippet children(a)}<input {...a} autocomplete="one-time-code" maxlength="20" bind:value={code} />{/snippet}
          </Field>
        </div>
        <div class="row">
          <button class="secondary" disabled={busy || !password || code.trim().length < 6} onclick={newCodes}>{t('tfa.new_codes')}</button>
          <button class="quiet danger" disabled={busy || !password || code.trim().length < 6} onclick={turnOff}><Icon name="alert" />{t('tfa.turn_off')}</button>
        </div>
      </form>
    {:else}
      {#if session.me?.two_factor_required}<div class="notice">{t('tfa.required')}</div>{/if}
      <p class="small">{t('tfa.intro')}</p>
      <form class="stack" onsubmit={(e) => { e.preventDefault(); start(); }}>
        <Field label={t('profile.current_password')} error={errors.of('password')}>
          {#snippet children(a)}<input {...a} type="password" autocomplete="current-password" required bind:value={password} />{/snippet}
        </Field>
        <button class="secondary" type="submit" disabled={busy || !password}>{t('tfa.start')}</button>
      </form>
    {/if}
  </div>
{/if}

<style>
  .title { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .title:focus { outline: none; }
  .title:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .steps { margin: 0; padding-left: 1.3em; display: grid; gap: 4px; }
  .qr { justify-self: start; padding: 8px; background: #fff; border-radius: var(--radius-sm); border: 1px solid var(--line); line-height: 0; }
  .qr svg { width: min(200px, 60vw); height: auto; }
  .key { display: block; font-size: 1rem; letter-spacing: 0.04em; margin-top: -6px; }
  .key span { white-space: nowrap; }
  .codes { margin: 0; padding: 0; list-style: none; display: grid; grid-template-columns: repeat(auto-fill, minmax(120px, 1fr)); gap: 6px; }
  .codes li { padding: 6px 10px; border: 1px dashed var(--line); border-radius: var(--radius-sm); background: var(--surface-2); text-align: center; }
  .codes code { font-size: 1rem; }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  @media (max-width: 480px) { .two { grid-template-columns: 1fr; } }
</style>
