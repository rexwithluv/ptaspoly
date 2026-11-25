<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { api, API, ApiError } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import PushSetup from '$lib/components/PushSetup.svelte';
  import { errorMessage, formatDateTime, t } from '$lib/i18n/index.svelte';
  import { session, setMe } from '$lib/session.svelte';

  const PIECES = ['octopus', 'empanada', 'bagpipe', 'scallop', 'umbrella', 'granary'];
  const KINDS = ['your_turn', 'turn_reminder', 'game_started', 'game_finished'];
  const me = session.me!;
  let profile = $state({ display_name: me.display_name, piece: me.piece, avatar_color: me.avatar_color, locale: me.locale });
  let prefs = $state<{ channel: string; kind: string; enabled: boolean }[]>([]);
  let sessions = $state<any[]>([]);
  let msg = $state<string | null>(null);
  let error = $state<string | null>(null);
  let pw = $state({ current_password: '', new_password: '' });
  let em = $state({ current_password: '', new_email: '' });
  let del = $state('');
  let invite = $state<string | null>(null);

  onMount(async () => {
    prefs = (await api('/me/notifications')).preferences;
    sessions = await api('/me/sessions');
  });

  async function run(fn: () => Promise<unknown>, ok?: string) {
    error = null; msg = null;
    try { await fn(); if (ok) msg = ok; }
    catch (err) { error = errorMessage(err instanceof ApiError ? err.code : undefined); }
  }
  const saveProfile = () => run(async () => setMe(await api('/me', { method: 'PATCH', body: profile })), t('profile.saved'));
  const savePrefs = () => run(async () => { prefs = (await api('/me/notifications', { method: 'PUT', body: { preferences: prefs } })).preferences; }, t('profile.saved'));
  const changePassword = () => run(async () => { await api('/me/password', { method: 'PUT', body: pw }); pw = { current_password: '', new_password: '' }; sessions = await api('/me/sessions'); }, t('profile.saved'));
  const changeEmail = () => run(async () => { await api('/me/email', { method: 'PUT', body: em }); }, t('profile.email_change_sent'));
  const resend = () => run(() => api('/me/resend-verification', { method: 'POST' }), t('welcome.verify_email'));
  const closeSession = (id: number) => run(async () => { await api(`/me/sessions/${id}`, { method: 'DELETE' }); sessions = sessions.filter((s) => s.id !== id); });
  const createInvite = () => run(async () => { invite = (await api('/invitations', { method: 'POST', body: { max_uses: 1, expires_days: 7 } })).link; });
  const deleteAccount = () => run(async () => {
    await api('/me', { method: 'DELETE', body: { password: del } });
    setMe(null);
    alert(t('profile.deleted'));
    goto(`${base}/login`);
  });
  const pref = (c: string, k: string) => prefs.find((p) => p.channel === c && p.kind === k);
</script>

<div class="container stack" style="max-width:720px">
  <h1>{t('profile.title')}</h1>
  <ErrorBox message={error} />
  {#if msg}<div class="notice">{msg}</div>{/if}

  <section class="card stack">
    <h2>{t('profile.basics')}</h2>
    <label>{t('auth.display_name')}<input maxlength="40" bind:value={profile.display_name} /></label>
    <div class="row">
      {#each PIECES as p}
        <button type="button" class="piecebtn" class:on={profile.piece === p} onclick={() => (profile.piece = p)} aria-label={t(`piece.${p}`)}>
          <Piece piece={p} color={profile.avatar_color} size={36} />
        </button>
      {/each}
    </div>
    <label>{t('profile.color')}<input type="color" bind:value={profile.avatar_color} style="max-width:90px" /></label>
    <label>{t('profile.language')}
      <select bind:value={profile.locale}><option value="es">{t('lang.es')}</option><option value="gl">{t('lang.gl')}</option></select>
    </label>
    <button onclick={saveProfile}>{t('common.save')}</button>
  </section>

  <section class="card stack">
    <h2>{t('profile.notifications')}</h2>
    <h3 class="small muted">{t('profile.this_device')}</h3>
    <PushSetup showInstructions={false} />
    {#if !me.email_verified}
      <p class="muted small">{t('profile.email_unverified')}</p>
      <button class="secondary small" onclick={resend}>{t('profile.resend')}</button>
    {/if}
    <table class="prefs">
      <thead><tr><th></th><th>{t('profile.channel.push')}</th><th>{t('profile.channel.email')}</th></tr></thead>
      <tbody>
        {#each KINDS as k}
          <tr><td>{t(`profile.kind.${k}`)}</td>
            {#each ['push', 'email'] as c}
              {@const p = pref(c, k)}
              <td>{#if p}<input type="checkbox" bind:checked={p.enabled} />{/if}</td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </table>
    <p class="muted small">{t('profile.notif_help')}</p>
    <button class="secondary" onclick={savePrefs}>{t('common.save')}</button>
  </section>

  <section class="card stack">
    <h2>{t('profile.invitations')}</h2>
    <p class="muted small">{t('profile.invite_help')}</p>
    <button class="secondary" onclick={createInvite}>{t('lobby.create_invite')}</button>
    {#if invite}<input readonly value={invite} onfocus={(e) => e.currentTarget.select()} />{/if}
  </section>

  <section class="card stack">
    <h2>{t('profile.security')}</h2>
    <h3>{t('profile.change_password')}</h3>
    <label>{t('profile.current_password')}<input type="password" autocomplete="current-password" bind:value={pw.current_password} /></label>
    <label>{t('profile.new_password')}<input type="password" autocomplete="new-password" minlength="10" bind:value={pw.new_password} /></label>
    <button class="secondary" onclick={changePassword}>{t('profile.change_password')}</button>
    <h3>{t('profile.change_email')}</h3>
    <label>{t('profile.new_email')}<input type="email" bind:value={em.new_email} /></label>
    <label>{t('profile.current_password')}<input type="password" autocomplete="current-password" bind:value={em.current_password} /></label>
    <button class="secondary" onclick={changeEmail}>{t('profile.change_email')}</button>
    <h3>{t('profile.sessions')}</h3>
    <ul class="sessions">
      {#each sessions as s (s.id)}
        <li class="row" style="justify-content:space-between">
          <span class="small">{(s.user_agent || '?').slice(0, 60)} · {formatDateTime(s.last_used_at)}
            {#if s.current}<span class="badge">{t('profile.current_session')}</span>{/if}</span>
          {#if !s.current}<button class="link small" onclick={() => closeSession(s.id)}>{t('profile.close_session')}</button>{/if}
        </li>
      {/each}
    </ul>
  </section>

  <section class="card stack">
    <h2>{t('profile.privacy')}</h2>
    <a class="btn secondary" href="{API}/me/export" download>⬇ {t('profile.export')}</a>
    <h3>{t('profile.delete')}</h3>
    <p class="muted small">{t('profile.delete_help')}</p>
    <label>{t('profile.delete_confirm')}<input type="password" autocomplete="current-password" bind:value={del} /></label>
    <button class="danger" disabled={!del} onclick={deleteAccount}>{t('profile.delete')}</button>
  </section>
</div>

<style>
  .piecebtn { background: none; padding: 4px; border: 2px solid transparent; min-height: auto; }
  .piecebtn.on { border-color: var(--moss); }
  .prefs { width: 100%; border-collapse: collapse; }
  .prefs td, .prefs th { padding: 6px 4px; border-bottom: 1px solid var(--border); text-align: center; }
  .prefs td:first-child, .prefs th:first-child { text-align: left; }
  .sessions { list-style: none; padding: 0; margin: 0; display: grid; gap: 6px; }
</style>
