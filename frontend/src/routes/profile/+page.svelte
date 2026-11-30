<script lang="ts">
  import Icon from '$lib/components/Icon.svelte';
  import PasswordMeter from '$lib/components/PasswordMeter.svelte';
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { PLAYER_PALETTE } from '$lib/colors';
  import { api, API, ApiError } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import PushSetup from '$lib/components/PushSetup.svelte';
  import { describeAgent } from '$lib/device';
  import { errorMessage, formatDateTime, loc, t } from '$lib/i18n/index.svelte';
  import { session, setMe } from '$lib/session.svelte';
  import { SKINS, setUi, ui } from '$lib/theme.svelte';

  const PIECES = ['octopus', 'empanada', 'bagpipe', 'scallop', 'umbrella', 'granary', 'cow', 'witch', 'lighthouse', 'barnacle'];
  const KINDS = ['your_turn', 'turn_reminder', 'game_started', 'game_finished', 'trade_offer', 'trade_result', 'auction_opened', 'auction_won', 'game_invite'];
  const SWATCH: Record<string, string[]> = {
    tradicional: ['#cdb98f', '#f6eedb', '#8c1c2c', '#1f3b7a'],
    casina: ['#e7e4dc', '#fbfaf6', '#36612f', '#1f5f7a'],
    duro: ['#ece1c8', '#fffaf0', '#a8402a', '#2c6a4e'],
    burbuja: ['#ffe9f2', '#ffffff', '#b3125a', '#0b6f79'],
    rua: ['#e9edf3', '#ffffff', '#1c4b9b', '#f2c200']
  };
  /** each skin's name is written in its own display font, as a preview */
  const SKIN_FONT: Record<string, string> = {
    tradicional: "'Abril Fatface', serif", casina: "'Fraunces', serif", duro: "'Bricolage Grotesque', sans-serif",
    burbuja: "'Baloo 2', sans-serif", rua: "'Space Grotesk', sans-serif"
  };
  const me = session.me!;
  const toMin = (v: string) => { const [h, m] = v.split(':').map(Number); return h * 60 + m; };
  const toTime = (n: number | null) => (n == null ? '' : `${String(Math.floor(n / 60)).padStart(2, '0')}:${String(n % 60).padStart(2, '0')}`);
  const zones = (Intl as unknown as { supportedValuesOf?: (k: string) => string[] }).supportedValuesOf?.('timeZone') ?? ['Europe/Madrid', 'Atlantic/Canary', 'Europe/Lisbon', 'UTC'];
  let quietOn = $state(me.quiet_start != null);
  let quietFrom = $state(toTime(me.quiet_start ?? 23 * 60));
  let quietTo = $state(toTime(me.quiet_end ?? 8 * 60));
  let timezone = $state(me.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone || 'Europe/Madrid');
  let awayDate = $state(me.away_until ? me.away_until.slice(0, 10) : '');
  const awayActive = $derived(session.me?.away_until && new Date(session.me.away_until + 'Z') > new Date());
  let profile = $state({
    display_name: me.display_name, piece: me.piece, avatar_color: me.avatar_color, locale: me.locale,
    username: me.username ?? me.username_suggestion ?? '', pronouns: me.pronouns ?? '', address: me.address ?? 'n'
  });
  let prefs = $state<{ channel: string; kind: string; enabled: boolean }[]>([]);
  let sessions = $state<any[]>([]);
  let msg = $state<string | null>(null);
  let error = $state<string | null>(null);
  let pw = $state({ current_password: '', new_password: '' });
  let em = $state({ current_password: '', new_email: '' });
  let del = $state('');
  let invite = $state<string | null>(null);

  type Stats = { games: { played: number; active: number; finished: number; won: number }; rent: { total: number; week: number };
    best_square: { name: Record<string, string>; amount: number } | null; on_time_streak: number };
  let stats = $state<Stats | null>(null);
  onMount(async () => {
    api<Stats>('/me/stats').then((s) => (stats = s)).catch(() => {});
    prefs = (await api('/me/notifications')).preferences;
    sessions = await api('/me/sessions');
  });

  async function run(fn: () => Promise<unknown>, ok?: string) {
    error = null; msg = null;
    try { await fn(); if (ok) msg = t(ok); }
    catch (err) { error = errorMessage(err instanceof ApiError ? err.code : undefined); }
  }
  const saveProfile = () => run(async () => {
    const updated = await api('/me', { method: 'PATCH', body: { ...profile, username: profile.username.trim() || undefined } });
    setMe(updated);
    profile.username = updated.username ?? profile.username;
  }, 'profile.saved');
  const savePrefs = () => run(async () => { prefs = (await api('/me/notifications', { method: 'PUT', body: { preferences: prefs } })).preferences; }, 'profile.saved');
  const changePassword = () => run(async () => { await api('/me/password', { method: 'PUT', body: pw }); pw = { current_password: '', new_password: '' }; sessions = await api('/me/sessions'); }, 'profile.saved');
  const changeEmail = () => run(async () => { await api('/me/email', { method: 'PUT', body: em }); }, 'profile.email_change_sent');
  const resend = () => run(() => api('/me/resend-verification', { method: 'POST' }), 'welcome.verify_email');
  const closeOthers = () => run(async () => { await api('/me/sessions/close-others', { method: 'POST' }); sessions = sessions.filter((s) => s.current); }, 'profile.saved');
  const SECTIONS = [
    ['basics', 'profile.basics'], ['stats', 'stats.title'], ['appearance', 'appearance.title'], ['away', 'away.title'], ['quiet', 'quiet.title'],
    ['notifications', 'profile.notifications'], ['invite', 'profile.invitations'], ['security', 'profile.security'], ['data', 'profile.privacy']
  ] as const;
  const closeSession = (id: number) => run(async () => { await api(`/me/sessions/${id}`, { method: 'DELETE' }); sessions = sessions.filter((s) => s.id !== id); });
  const createInvite = () => run(async () => { invite = (await api('/invitations', { method: 'POST', body: { max_uses: 1, expires_days: 7 } })).link; });
  const deleteAccount = () => run(async () => {
    await api('/me', { method: 'DELETE', body: { password: del } });
    setMe(null);
    alert(t('profile.deleted'));
    goto(`${base}/login`);
  });
  const pref = (c: string, k: string) => prefs.find((p) => p.channel === c && p.kind === k);
  const saveQuiet = () => run(async () => setMe(await api('/me', { method: 'PATCH', body: quietOn
    ? { quiet_start: toMin(quietFrom), quiet_end: toMin(quietTo), timezone }
    : { quiet_start: null, quiet_end: null, timezone } })), 'profile.saved');
  const goAway = () => run(async () => setMe(await api('/me', { method: 'PATCH', body: { away_until: `${awayDate}T23:59:00` } })), 'profile.saved');
  const comeBack = () => run(async () => { awayDate = ''; setMe(await api('/me', { method: 'PATCH', body: { away_until: null } })); }, 'profile.saved');
</script>

<div class="container stack" style="max-width:720px">
  <h1>{t('profile.title')}</h1>
  {#if session.me?.is_admin}<a class="admin-link" href="{base}/admin">{t('admin.open')} ›</a>{/if}
  <!-- a long page: jump straight to a section (#79) -->
  <nav class="jump" aria-label={t('profile.sections')}>
    {#each SECTIONS as [id, label] (id)}<a href="#p-{id}">{t(label)}</a>{/each}
  </nav>
  <ErrorBox message={error} />
  {#if msg}<div class="notice">{msg}</div>{/if}

  <section class="card stack" id="p-basics">
    <h2>{t('profile.basics')}</h2>
    <label>{t('auth.display_name')}<input maxlength="40" bind:value={profile.display_name} /></label>
    <label>{t('profile.username')}
      <span class="nick"><span aria-hidden="true">@</span><input maxlength="20" autocapitalize="none" autocomplete="username" spellcheck="false"
        pattern="[A-Za-z0-9_]{'{'}3,20{'}'}" aria-describedby="username-help" bind:value={profile.username} /></span>
      <span class="small muted" id="username-help">{t('profile.username_help')}</span>
    </label>
    <fieldset class="address">
      <legend>{t('profile.address')}</legend>
      {#each ['f', 'm', 'n'] as const as a (a)}
        <label class="radio"><input type="radio" name="address" value={a} bind:group={profile.address} /> {t(`profile.address_${a}`)}</label>
      {/each}
      <span class="small muted">{t('profile.address_help')}</span>
    </fieldset>
    <label>{t('profile.pronouns')}<input maxlength="20" aria-describedby="pronouns-help" bind:value={profile.pronouns} />
      <span class="small muted" id="pronouns-help">{t('profile.pronouns_help')}</span>
    </label>
    <div class="pieces" role="radiogroup" aria-label={t('auth.piece')}>
      {#each PIECES as p}
        <button type="button" role="radio" aria-checked={profile.piece === p} class="piecebtn plain" class:on={profile.piece === p} onclick={() => (profile.piece = p)}>
          <Piece piece={p} color={profile.avatar_color} size={36} ring />
          <span class="small">{t(`piece.${p}`)}</span>
        </button>
      {/each}
    </div>
    <fieldset class="colors">
      <legend>{t('profile.color')}</legend>
      <div class="swatches">
        {#each PLAYER_PALETTE as c, i (c)}
          <label class="swatch" style="--c: {c}" title={t('profile.color_n', { n: i + 1 })}>
            <input type="radio" name="color" value={c} bind:group={profile.avatar_color} aria-label={t('profile.color_n', { n: i + 1 })} />
          </label>
        {/each}
        <label class="swatch other">{t('profile.color_other')}<input type="color" bind:value={profile.avatar_color} /></label>
      </div>
      <span class="small muted">{t('profile.color_help')}</span>
    </fieldset>
    <label>{t('profile.language')}
      <select bind:value={profile.locale}><option value="es">{t('lang.es')}</option><option value="gl">{t('lang.gl')}</option></select>
    </label>
    <button onclick={saveProfile}>{t('common.save')}</button>
  </section>

  <section class="card stack" id="p-stats">
    <h2>{t('stats.title')}</h2>
    {#if stats}
      {#if stats.games.played === 0}
        <p>{t('stats.none')}</p>
      {:else}
        <ul class="facts">
          <li>{t('stats.games', stats.games)}</li>
          {#if stats.games.finished}<li>{t('stats.wins', stats.games)}</li>{/if}
          <li>{t('stats.rent', stats.rent)}</li>
          {#if stats.best_square}<li>{t('stats.best', { name: loc(stats.best_square.name), amount: stats.best_square.amount })}</li>{/if}
          {#if stats.on_time_streak}<li>{t('stats.streak', { n: stats.on_time_streak })}</li>{/if}
        </ul>
      {/if}
    {/if}
  </section>

  <section class="card stack" id="p-appearance">
    <h2>{t('appearance.title')}</h2>
    <div class="skins" role="radiogroup" aria-label={t('appearance.theme')}>
      {#each SKINS as skin (skin)}
        <button type="button" role="radio" aria-checked={ui.theme === skin} class="skin plain" class:on={ui.theme === skin} onclick={() => setUi({ theme: skin })}>
          <span class="sw">{#each SWATCH[skin] as c (c)}<i style="background:{c}"></i>{/each}</span>
          <strong style="font-family: {SKIN_FONT[skin]}; font-size: 1.15em">{t(`theme.${skin}`)}</strong>
          <span class="muted small">{t(`theme.${skin}.desc`)}</span>
        </button>
      {/each}
    </div>
    <label>{t('appearance.dark')}
      <select value={ui.dark} onchange={(e) => setUi({ dark: (e.currentTarget as HTMLSelectElement).value as 'auto' | 'light' | 'dark' })}>
        <option value="auto">{t('dark.auto')}</option><option value="light">{t('dark.light')}</option><option value="dark">{t('dark.dark')}</option>
      </select>
    </label>
    <label>{t('appearance.text')}
      <select value={ui.text} onchange={(e) => setUi({ text: (e.currentTarget as HTMLSelectElement).value as 'normal' | 'large' | 'xlarge' })}>
        <option value="normal">{t('text.normal')}</option><option value="large">{t('text.large')}</option><option value="xlarge">{t('text.xlarge')}</option>
      </select>
    </label>
    <label class="check"><input type="checkbox" checked={ui.contrast} onchange={(e) => setUi({ contrast: e.currentTarget.checked })} /> {t('appearance.contrast')}</label>
    <label class="check"><input type="checkbox" checked={ui.view === '3d'} onchange={(e) => setUi({ view: e.currentTarget.checked ? '3d' : '2d' })} /> {t('appearance.view3d')}</label>
    <label class="check"><input type="checkbox" checked={ui.sound} onchange={(e) => setUi({ sound: e.currentTarget.checked })} /> {t('appearance.sound')}</label>
    <label class="check"><input type="checkbox" checked={ui.motion === 'reduced'} onchange={(e) => setUi({ motion: e.currentTarget.checked ? 'reduced' : 'full' })} /> {t('appearance.motion')}</label>
    <h3>{t('appearance.play')}</h3>
    <label>{t('appearance.speed')}
      <select value={ui.speed} onchange={(e) => setUi({ speed: (e.currentTarget as HTMLSelectElement).value as 'normal' | 'slow' | 'step' })}>
        <option value="normal">{t('speed.normal')}</option><option value="slow">{t('speed.slow')}</option><option value="step">{t('speed.step')}</option>
      </select>
    </label>
    <label class="check"><input type="checkbox" checked={ui.auto_end} onchange={(e) => setUi({ auto_end: e.currentTarget.checked })} /> {t('appearance.auto_end')}</label>
    <label class="check"><input type="checkbox" checked={ui.narrator} onchange={(e) => setUi({ narrator: e.currentTarget.checked })} /> {t('appearance.narrator')}</label>
    {#if ui.narrator}
      <label class="check"><input type="checkbox" checked={ui.narrator_voice} onchange={(e) => setUi({ narrator_voice: e.currentTarget.checked })} /> {t('appearance.narrator_voice')}</label>
    {/if}
  </section>

  <section class="card stack" id="p-away">
    <h2>{t('away.title')}</h2>
    <p class="muted small">{t('away.help')}</p>
    {#if awayActive && session.me?.away_until}
      <div class="notice">{t('away.on', { when: formatDateTime(session.me.away_until) })}</div>
      <button class="secondary" onclick={comeBack}>{t('away.stop')}</button>
    {:else}
      <label>{t('away.until')}<input type="date" bind:value={awayDate} min={new Date().toISOString().slice(0, 10)} /></label>
      <button class="secondary" disabled={!awayDate} onclick={goAway}>{t('away.start')}</button>
    {/if}
  </section>

  <section class="card stack" id="p-quiet">
    <h2>{t('quiet.title')}</h2>
    <p class="muted small">{t('quiet.help')}</p>
    <label class="check"><input type="checkbox" bind:checked={quietOn} /> {t('quiet.enable')}</label>
    {#if quietOn}
      <div class="two">
        <label>{t('quiet.from')}<input type="time" bind:value={quietFrom} /></label>
        <label>{t('quiet.to')}<input type="time" bind:value={quietTo} /></label>
      </div>
    {/if}
    <label>{t('quiet.timezone')}
      <select bind:value={timezone}>{#each zones as z (z)}<option value={z}>{z}</option>{/each}</select>
    </label>
    <button class="secondary" onclick={saveQuiet}>{t('common.save')}</button>
  </section>

  <section class="card stack" id="p-notifications">
    <h2>{t('profile.notifications')}</h2>
    <h3 class="small muted">{t('profile.this_device')}</h3>
    <PushSetup showInstructions={false} />
    {#if me.email_available && !me.email_verified}
      <p class="muted small">{t('profile.email_unverified')}</p>
      <button class="secondary small" onclick={resend}>{t('profile.resend')}</button>
    {/if}
    <table class="prefs">
      <thead><tr><th></th><th>{t('profile.channel.push')}</th>{#if me.email_available}<th>{t('profile.channel.email')}</th>{/if}</tr></thead>
      <tbody>
        {#each KINDS as k}
          <tr><td>{t(`profile.kind.${k}`)}</td>
            {#each me.email_available ? ['push', 'email'] : ['push'] as c}
              {@const p = pref(c, k)}
              <td>{#if p}<input type="checkbox" bind:checked={p.enabled} aria-label={`${t(`profile.kind.${k}`)}: ${t(`profile.channel.${c}`)}`} />{/if}</td>
            {/each}
          </tr>
        {/each}
      </tbody>
    </table>
    {#if me.email_available}<p class="muted small">{t('profile.notif_help')}</p>{/if}
    <button class="secondary" onclick={savePrefs}>{t('common.save')}</button>
  </section>

  <section class="card stack" id="p-invite">
    <h2>{t('profile.invitations')}</h2>
    <p class="muted small">{t('profile.invite_help')}</p>
    <button class="secondary" onclick={createInvite}>{t('lobby.create_invite')}</button>
    {#if invite}<input readonly value={invite} onfocus={(e) => e.currentTarget.select()} />{/if}
  </section>

  <section class="card stack" id="p-security">
    <h2>{t('profile.security')}</h2>
    <h3>{t('profile.change_password')}</h3>
    <label>{t('profile.current_password')}<input type="password" autocomplete="current-password" bind:value={pw.current_password} /></label>
    <label>{t('profile.new_password')}<input type="password" autocomplete="new-password" minlength="10" bind:value={pw.new_password} /><PasswordMeter password={pw.new_password} /></label>
    <button class="secondary" onclick={changePassword}>{t('profile.change_password')}</button>
    {#if me.email_available}
    <h3>{t('profile.change_email')}</h3>
    <label>{t('profile.new_email')}<input type="email" bind:value={em.new_email} /></label>
    <label>{t('profile.current_password')}<input type="password" autocomplete="current-password" bind:value={em.current_password} /></label>
    <button class="secondary" onclick={changeEmail}>{t('profile.change_email')}</button>
    {/if}
    <div class="row spread"><h3>{t('profile.sessions')}</h3>
      {#if sessions.length > 1}<button class="secondary small" onclick={closeOthers}>{t('profile.close_others')}</button>{/if}</div>
    <ul class="sessions">
      {#each sessions as s (s.id)}
        <li class="row" style="justify-content:space-between">
          <span class="small">{describeAgent(s.user_agent)} · {formatDateTime(s.last_used_at)}
            {#if s.current}<span class="badge">{t('profile.current_session')}</span>{/if}</span>
          {#if !s.current}<button class="link small" onclick={() => closeSession(s.id)}>{t('profile.close_session')}</button>{/if}
        </li>
      {/each}
    </ul>
  </section>

  <section class="card stack" id="p-data">
    <h2>{t('profile.privacy')}</h2>
    <a class="btn secondary" href="{API}/me/export" download><Icon name="download" /> {t('profile.export')}</a>
    <h3>{t('profile.delete')}</h3>
    <p class="muted small">{t('profile.delete_help')}</p>
    <label>{t('profile.delete_confirm')}<input type="password" autocomplete="current-password" bind:value={del} /></label>
    <button class="danger" disabled={!del} onclick={deleteAccount}>{t('profile.delete')}</button>
  </section>
</div>

<style>
  .jump { display: flex; flex-wrap: wrap; gap: 6px; }
  .jump a { padding: 6px 12px; border-radius: 999px; border: 1px solid var(--line); background: var(--surface); color: var(--text); text-decoration: none; font-size: 0.85rem; }
  section[id] { scroll-margin-top: 80px; }
  .pieces { display: grid; grid-template-columns: repeat(auto-fill, minmax(76px, 1fr)); gap: 6px; }
  .piecebtn { display: grid; justify-items: center; gap: 4px; padding: 8px 4px; border-radius: var(--radius); border: 2px solid transparent; color: var(--text); background: transparent; }
  .piecebtn.on { border-color: var(--accent); background: var(--surface-2); font-weight: 800; }
  .prefs { width: 100%; border-collapse: collapse; }
  .prefs td, .prefs th { padding: 6px 4px; border-bottom: 1px solid var(--border); text-align: center; }
  .prefs td:first-child, .prefs th:first-child { text-align: left; }
  .sessions { list-style: none; padding: 0; margin: 0; display: grid; gap: 6px; }
  .skins { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 8px; }
  .skin { display: grid; gap: 4px; justify-items: start; text-align: left; padding: 10px; border-radius: var(--radius-sm); border: 2px solid var(--line); background: var(--surface-2); color: var(--text); }
  .skin.on { border-color: var(--accent); }
  .sw { display: flex; gap: 3px; }
  .sw i { width: 18px; height: 18px; border-radius: 5px; border: 1px solid var(--line); }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .nick { display: flex; align-items: center; gap: 4px; font-weight: 700; }
  .nick input { flex: 1; }
  fieldset.address { border: 0; padding: 0; margin: 0; display: grid; gap: 6px; }
  fieldset.address legend { font-weight: 700; padding: 0; margin-bottom: 4px; }
  .radio { display: flex; align-items: center; gap: 8px; min-height: 32px; font-weight: 400; }
  fieldset.colors { border: 0; padding: 0; margin: 0; display: grid; gap: 6px; }
  fieldset.colors legend { font-weight: 700; padding: 0; margin-bottom: 4px; }
  .swatches { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .swatch { position: relative; width: 44px; height: 44px; border-radius: 50%; background: var(--c); border: 3px solid var(--surface); box-shadow: 0 0 0 2px var(--text); cursor: pointer; }
  .swatch input[type='radio'] { position: absolute; inset: 0; opacity: 0; margin: 0; cursor: pointer; }
  .swatch:has(input:checked) { box-shadow: 0 0 0 2px var(--text), 0 0 0 5px var(--primary); }
  .swatch:has(input:focus-visible) { outline: 3px solid var(--primary); outline-offset: 4px; }
  .swatch.other { width: auto; border-radius: 999px; padding: 0 6px 0 12px; display: flex; align-items: center; gap: 6px; background: var(--surface); font-weight: 700; font-size: 0.9rem; }
  .swatch.other input { width: 32px; height: 32px; border: 0; padding: 0; background: none; }
  label > .small.muted { font-weight: 400; display: block; margin-top: 4px; }
  .facts { margin: 0; padding-left: 1.2em; display: grid; gap: 6px; font-size: 1.05rem; line-height: 1.4; }
</style>
