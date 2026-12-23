<script lang="ts">
  import BackLink from '$lib/components/BackLink.svelte';
  import ChatBoxPreview from '$lib/components/ChatBoxPreview.svelte';
  import PropsViewPreview from '$lib/components/PropsViewPreview.svelte';
  import { PROPS_VIEWS } from '$lib/propsview';
  /*
   * Settings (#111): how the app works for you. Language, appearance, playing, notices, holidays
   * and quiet hours, invitations, security and your data. Who you are lives in the profile.
   */
  import Icon from '$lib/components/Icon.svelte';
  import { APP_NAME } from '$lib/brand';
  import CopyLink from '$lib/components/CopyLink.svelte';
  import PasswordMeter from '$lib/components/PasswordMeter.svelte';
  import { onMount } from 'svelte';
  import { goto, replaceState } from '$app/navigation';
  import { base } from '$app/paths';
  import { api, API, ApiError } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import PushSetup from '$lib/components/PushSetup.svelte';
  import TwoFactor from '$lib/components/TwoFactor.svelte';
  import { describeAgent } from '$lib/device';
  import { errorMessage, formatDateTime, t } from '$lib/i18n/index.svelte';
  import { session, setMe } from '$lib/session.svelte';
  import { SKINS, setUi, ui } from '$lib/theme.svelte';

  const KINDS = ['your_turn', 'turn_reminder', 'game_started', 'game_finished', 'trade_offer', 'trade_result', 'auction_opened', 'auction_won', 'chat_mention', 'game_invite', 'friend_request', 'friend_accepted', 'friend_invite'];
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
  let locale = $state(me.locale);
  let quietOn = $state(me.quiet_start != null);
  let quietFrom = $state(toTime(me.quiet_start ?? 23 * 60));
  let quietTo = $state(toTime(me.quiet_end ?? 8 * 60));
  let timezone = $state(me.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone || 'Europe/Madrid');
  let awayDate = $state(me.away_until ? me.away_until.slice(0, 10) : '');
  const awayActive = $derived(session.me?.away_until && new Date(session.me.away_until + 'Z') > new Date());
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
    try { await fn(); if (ok) msg = t(ok); }
    catch (err) { error = errorMessage(err instanceof ApiError ? err.code : undefined); }
  }
  const saveLocale = () => run(async () => setMe(await api('/me', { method: 'PATCH', body: { locale } })), 'profile.saved');
  const savePrefs = () => run(async () => { prefs = (await api('/me/notifications', { method: 'PUT', body: { preferences: prefs } })).preferences; }, 'profile.saved');
  const changePassword = () => run(async () => { await api('/me/password', { method: 'PUT', body: pw }); pw = { current_password: '', new_password: '' }; sessions = await api('/me/sessions'); }, 'profile.saved');
  const changeEmail = () => run(async () => { await api('/me/email', { method: 'PUT', body: em }); }, 'profile.email_change_sent');
  const resend = () => run(() => api('/me/resend-verification', { method: 'POST' }), 'welcome.verify_email');
  const closeOthers = () => run(async () => { await api('/me/sessions/close-others', { method: 'POST' }); sessions = sessions.filter((s) => s.current); }, 'profile.saved');
  const SECTIONS = [
    ['language', 'settings.language'], ['appearance', 'appearance.title'], ['play', 'appearance.play'], ['away', 'away.title'], ['quiet', 'quiet.title'],
    ['notifications', 'profile.notifications'], ['invite', 'profile.invitations'], ['security', 'profile.security'], ['data', 'profile.privacy']
  ] as const;
  type SectionId = (typeof SECTIONS)[number][0];
  const LABEL = Object.fromEntries(SECTIONS) as Record<SectionId, string>;
  /** the order the page shows them in (two columns, then notifications across both) */
  const DESK_ORDER: SectionId[] = ['language', 'appearance', 'play', 'away', 'quiet', 'invite', 'security', 'data', 'notifications'];
  /*
   * A phone shows one section at a time, chosen in a row of tabs (the whole page measured
   * 8 screens on an iPhone). The address keeps the section (#p-security), so links still land
   * on it. A desktop keeps the long page with its row of jumps.
   */
  const PHONE_QUERY = '(max-width: 899px)';
  let phone = $state(typeof matchMedia === 'function' && matchMedia(PHONE_QUERY).matches);
  const fromHash = (): SectionId | null => {
    const id = typeof location === 'undefined' ? '' : location.hash.replace(/^#p-/, '');
    return SECTIONS.some(([s]) => s === id) ? (id as SectionId) : null;
  };
  let current = $state<SectionId>(fromHash() ?? 'language');
  onMount(() => {
    const mq = matchMedia(PHONE_QUERY);
    const onMedia = () => (phone = mq.matches);
    const onHash = () => { const id = fromHash(); if (id) { current = id; if (mq.matches) reveal(id); } };
    // not a phone: the index marks the section being read (the lowest one whose top has gone past the header)
    const onScroll = () => {
      if (mq.matches) return;
      const line = (parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--top-chrome')) || 64) + 40;
      let best: SectionId | null = null, top = -Infinity;
      for (const id of DESK_ORDER) {
        const r = document.getElementById(`p-${id}`)?.getBoundingClientRect();
        if (r && r.top <= line && r.top > top) { top = r.top; best = id; }
      }
      if (innerHeight + scrollY >= document.documentElement.scrollHeight - 2) best = 'notifications';
      current = best ?? DESK_ORDER[0];
    };
    mq.addEventListener('change', onMedia);
    addEventListener('hashchange', onHash);
    addEventListener('scroll', onScroll, { passive: true });
    // arriving from a link (#p-security): the browser scrolls to the section; on a phone, show it from its top
    if (mq.matches && fromHash()) requestAnimationFrame(() => reveal(current));
    return () => { mq.removeEventListener('change', onMedia); removeEventListener('hashchange', onHash); removeEventListener('scroll', onScroll); };
  });
  /** a phone: the page from its top, and the chosen tab in sight in its row */
  function reveal(id: SectionId) {
    scrollTo({ top: 0 });
    const tab = document.getElementById(`t-${id}`);
    const row = tab?.parentElement;
    if (tab && row) row.scrollLeft = Math.max(0, tab.offsetLeft - (row.clientWidth - tab.offsetWidth) / 2);
  }
  function choose(id: SectionId, focus = false) {
    current = id;
    replaceState(`#p-${id}`, {});
    reveal(id);
    if (focus) document.getElementById(`t-${id}`)?.focus({ preventScroll: true });
  }
  function tabKeys(e: KeyboardEvent) {
    const i = SECTIONS.findIndex(([id]) => id === current);
    const n = SECTIONS.length;
    const to = { ArrowRight: i + 1, ArrowLeft: i - 1 + n, Home: 0, End: n - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    choose(SECTIONS[to % n][0], true);
  }
  /** on a phone each section is a tab panel, and only the chosen one is shown */
  const panel = (id: SectionId) => (phone ? { role: 'tabpanel', 'aria-labelledby': `t-${id}`, hidden: current !== id } : {});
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

<svelte:head><title>{t('settings.title')} · {APP_NAME}</title></svelte:head>

<div class="container stack settings">
  <BackLink />
  <h1>{t('settings.title')}</h1>
  {#if phone}
    <!-- svelte-ignore a11y_interactive_supports_focus -->
    <!-- a row that slides sideways on purpose (the layout check reaches its tabs by sliding it) -->
    <div class="tabs" role="tablist" data-slides aria-label={t('settings.sections')} onkeydown={tabKeys}>
      {#each SECTIONS as [id, label] (id)}
        <button type="button" class="tab" role="tab" id="t-{id}" aria-controls="p-{id}" aria-selected={current === id}
          tabindex={current === id ? 0 : -1} onclick={() => choose(id)}>{t(label)}</button>
      {/each}
    </div>
  {:else}
    <!-- a long page: jump straight to a section (#79); on a computer, an index held on the left -->
    <nav class="jump" aria-label={t('settings.sections')}>
      {#each DESK_ORDER as id (id)}<a href="#p-{id}" aria-current={current === id ? 'location' : undefined}>{t(LABEL[id])}</a>{/each}
    </nav>
  {/if}
  <div class="main stack">
  <ErrorBox message={error} />
  {#if msg}<div class="notice">{msg}</div>{/if}

  <!-- a computer (1000 px and more): the cards in two columns, the notifications table across both -->
  <div class="cols stack">
  <div class="col stack">
  <section class="card stack" id="p-language" {...panel('language')}>
    <h2>{t('settings.language')}</h2>
    <label>{t('profile.language')}
      <select bind:value={locale}><option value="es">{t('lang.es')}</option><option value="gl">{t('lang.gl')}</option></select>
    </label>
    <button class="secondary" onclick={saveLocale}>{t('common.save')}</button>
  </section>
  <section class="card stack" id="p-appearance" {...panel('appearance')}>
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
    <label class="check"><input type="checkbox" checked={ui.motion === 'reduced'} onchange={(e) => setUi({ motion: e.currentTarget.checked ? 'reduced' : 'full' })} /> {t('appearance.motion')}</label>
  </section>
  <section class="card stack" id="p-play" {...panel('play')}>
    <h2>{t('appearance.play')}</h2>
    <label>{t('appearance.speed')}
      <select value={ui.speed} onchange={(e) => setUi({ speed: (e.currentTarget as HTMLSelectElement).value as 'normal' | 'slow' | 'step' })}>
        <option value="normal">{t('speed.normal')}</option><option value="slow">{t('speed.slow')}</option><option value="step">{t('speed.step')}</option>
      </select>
    </label>
    <label class="check"><input type="checkbox" checked={ui.sound} onchange={(e) => setUi({ sound: e.currentTarget.checked })} /> {t('appearance.sound')}</label>
    <!-- background music: off by default; its volume once it is on (saved when the slider is let go) -->
    <label class="check music">
      <input type="checkbox" checked={ui.music} onchange={(e) => setUi({ music: e.currentTarget.checked })} aria-labelledby="music-label" aria-describedby="music-help" />
      <span><span id="music-label">{t('appearance.music')}</span><span class="small muted block" id="music-help">{t('appearance.music_help')}</span></span>
    </label>
    {#if ui.music}
      <div class="music-volume">
        <label for="music-volume">{t('appearance.music_volume')}</label>
        <div class="row">
          <input id="music-volume" type="range" min="0" max="100" step="5" value={ui.music_volume} aria-valuetext="{ui.music_volume} %"
            oninput={(e) => (ui.music_volume = Number(e.currentTarget.value))}
            onchange={(e) => setUi({ music_volume: Number(e.currentTarget.value) })} />
          <output for="music-volume" class="num">{ui.music_volume} %</output>
        </div>
        {#if !ui.sound}<p class="small muted">{t('appearance.music_needs_sound')}</p>{/if}
      </div>
    {/if}
    <label class="check"><input type="checkbox" checked={ui.auto_end} onchange={(e) => setUi({ auto_end: e.currentTarget.checked })} /> {t('appearance.auto_end')}</label>
    <label>{t('appearance.chat_order')}
      <select value={ui.chat_order} onchange={(e) => setUi({ chat_order: (e.currentTarget as HTMLSelectElement).value as 'old_first' | 'new_first' })}>
        <option value="old_first">{t('chat_order.old_first')}</option><option value="new_first">{t('chat_order.new_first')}</option>
      </select>
    </label>
    <fieldset class="boxes">
      <legend>{t('appearance.chat_box')}</legend>
      <div class="box-opts">
        {#each ['bar', 'card'] as const as kind (kind)}
          <label class="box-opt" class:on={(ui.chat_box ?? 'bar') === kind}>
            <input type="radio" name="chat-box" value={kind} checked={(ui.chat_box ?? 'bar') === kind} onchange={() => setUi({ chat_box: kind })} />
            <ChatBoxPreview {kind} />
            <span class="box-name">{t(`chat_box.${kind}`)}</span>
          </label>
        {/each}
      </div>
    </fieldset>
    <fieldset class="boxes">
      <legend>{t('appearance.props_view')}</legend>
      <div class="box-opts">
        {#each PROPS_VIEWS as kind (kind)}
          <label class="box-opt" class:on={(ui.props_view ?? 'list') === kind}>
            <input type="radio" name="props-view" value={kind} checked={(ui.props_view ?? 'list') === kind} onchange={() => setUi({ props_view: kind })} />
            <PropsViewPreview {kind} />
            <span class="box-name">{t(`props_view.${kind}`)}</span>
          </label>
        {/each}
      </div>
    </fieldset>
    <label class="check"><input type="checkbox" checked={ui.narrator} onchange={(e) => setUi({ narrator: e.currentTarget.checked })} /> {t('appearance.narrator')}</label>
    {#if ui.narrator}
      <label class="check"><input type="checkbox" checked={ui.narrator_voice} onchange={(e) => setUi({ narrator_voice: e.currentTarget.checked })} /> {t('appearance.narrator_voice')}</label>
    {/if}
  </section>
  <section class="card stack" id="p-away" {...panel('away')}>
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
  </div>
  <div class="col stack">
  <section class="card stack" id="p-quiet" {...panel('quiet')}>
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
  <section class="card stack" id="p-invite" {...panel('invite')}>
    <h2>{t('profile.invitations')}</h2>
    <p class="muted small">{t('profile.invite_help')}</p>
    <button class="secondary" onclick={createInvite}>{t('lobby.create_invite')}</button>
    {#if invite}<CopyLink value={invite} label={t('admin.link')} autocopy />{/if}
  </section>
  <section class="card stack" id="p-security" {...panel('security')}>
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
    <TwoFactor />
    <div class="row spread"><h3>{t('profile.sessions')}</h3>
      {#if sessions.length > 1}<button class="secondary small" onclick={closeOthers}>{t('profile.close_others')}</button>{/if}</div>
    <ul class="sessions">
      {#each sessions as s (s.id)}
        <li class="row" style="justify-content:space-between">
          <span class="small">{describeAgent(s.user_agent)} · {formatDateTime(s.last_used_at)}
            {#if s.current}<span class="badge">{t('profile.current_session')}</span>{/if}</span>
          {#if !s.current}<button class="quiet danger small" onclick={() => closeSession(s.id)}><Icon name="alert" />{t('profile.close_session')}</button>{/if}
        </li>
      {/each}
    </ul>
  </section>
  <section class="card stack" id="p-data" {...panel('data')}>
    <h2>{t('profile.privacy')}</h2>
    <a class="btn secondary" href="{API}/me/export" download><Icon name="download" /> {t('profile.export')}</a>
    <h3>{t('profile.delete')}</h3>
    <p class="muted small">{t('profile.delete_help')}</p>
    <label>{t('profile.delete_confirm')}<input type="password" autocomplete="current-password" bind:value={del} /></label>
    <button class="danger" disabled={!del} onclick={deleteAccount}>{t('profile.delete')}</button>
  </section>
  </div>
  </div>

  <section class="card stack" id="p-notifications" {...panel('notifications')}>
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
  </div>
</div>

<style>
  .jump { display: flex; flex-wrap: wrap; gap: 6px; }
  .jump a { padding: 6px 12px; border-radius: var(--radius-choice); border: 1px solid var(--line); background: var(--surface); color: var(--text); text-decoration: none; font-size: 0.85rem; }
  section[id] { scroll-margin-top: 80px; }
  section[hidden] { display: none !important; }
  .settings { max-width: 720px; }
  /* a phone shows one section: the column that holds none of it takes no room */
  .col:not(:has(> section:not([hidden]))), .cols:not(:has(section:not([hidden]))) { display: none; }
  /* spaced with gaps, so the sections a phone hides leave no space behind */
  @media (max-width: 999px) {
    .main, .cols, .col { display: flex; flex-direction: column; gap: 12px; }
    .main.stack > *, .cols.stack > *, .col.stack > * { margin-top: 0; }
  }
  @media (min-width: 1000px) {
    .settings { max-width: 1140px; display: grid; grid-template-columns: 200px minmax(0, 1fr); column-gap: 24px; row-gap: 12px; align-items: start; }
    .settings.stack > * + *, .cols.stack > * + * { margin-top: 0; }
    .col.stack > * + * { margin-top: 16px; }
    .settings > h1 { grid-column: 1 / -1; }
    .main { grid-column: 2; }
    .main.stack > * + * { margin-top: 16px; }
    .cols { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 16px; align-items: start; }
    .jump { position: sticky; top: calc(var(--top-chrome, 64px) + 12px); flex-direction: column; flex-wrap: nowrap; gap: 2px; }
    .jump a { border: 0; background: none; padding: 9px 12px; border-radius: var(--radius-sm); font-size: 0.95rem; font-weight: 700; }
    .jump a:hover { background: var(--surface-2); }
    /* the section being read: a bar on its left and its own background, not only a colour */
    .jump a[aria-current] { background: var(--surface); box-shadow: inset 4px 0 0 var(--accent); }
  }
  /* phones: the sections as a row of tabs that slides sideways, held under the header */
  .tabs {
    position: sticky; top: var(--top-chrome, 64px); z-index: 5; display: flex; overflow-x: auto; scrollbar-width: none;
    margin-inline: -16px; padding-inline: 8px; background: var(--bg); border-bottom: 2px solid var(--line);
  }
  .tabs::-webkit-scrollbar { display: none; }
  /* flat in every theme (themes style buttons with a strong selector) */
  :global(:root[data-skin]) .tabs button.tab.tab {
    flex: none; white-space: nowrap; min-height: 44px; padding: 10px 12px; margin: 0; border: 0; border-radius: 0;
    background: transparent; box-shadow: none; color: var(--muted); font: inherit; font-size: 0.95rem; text-transform: none; letter-spacing: 0;
  }
  :global(:root[data-skin]) .tabs button.tab.tab[aria-selected='true'] { color: var(--text); font-weight: 800; box-shadow: inset 0 -3px 0 var(--accent); }
  .prefs { width: 100%; border-collapse: collapse; }
  .prefs td, .prefs th { padding: 6px 4px; border-bottom: 1px solid var(--border); text-align: center; }
  .prefs td:first-child, .prefs th:first-child { text-align: left; }
  .sessions { list-style: none; padding: 0; margin: 0; display: grid; gap: 6px; }
  .skins { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 8px; }
  .skin { display: grid; gap: 4px; justify-items: start; text-align: left; padding: 10px; border-radius: var(--radius-sm); border: 2px solid var(--line); background: var(--surface-2); color: var(--text); }
  .skin.on { border-color: var(--accent); }
  .sw { display: flex; gap: 3px; }
  .sw i { width: 18px; height: 18px; border-radius: 5px; border: 1px solid var(--line); }
  .block { display: block; margin-top: 2px; }
  .check.music input { margin-top: 3px; flex: none; }
  .music-volume { display: grid; gap: 4px; }
  .music-volume p { margin: 0; }
  .music-volume .row { display: flex; align-items: center; gap: 12px; }
  .music-volume input { flex: 1; min-width: 0; margin: 0; border: 0; background: none; }
  .music-volume output { min-width: 4.5ch; text-align: right; }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .boxes { display: grid; gap: 6px; border: 0; padding: 0; margin: 8px 0 0; }
  .boxes legend { font-weight: 700; padding: 0; margin-bottom: 6px; }
  .box-opts { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(180px, 100%), 1fr)); gap: 8px; }
  .box-opt { position: relative; display: grid; gap: 6px; padding: 8px; border: 1.5px solid var(--control); border-radius: var(--radius-sm); cursor: pointer; font-weight: 400; background: var(--surface); }
  .box-opt input { position: absolute; top: 12px; right: 12px; margin: 0; }
  .box-opt.on { border: 2px solid var(--focus); box-shadow: 0 0 0 2px var(--focus); }
  .box-opt.on .box-name { font-weight: 700; }
  .box-opt:has(input:focus-visible) { outline: 3px solid var(--focus); outline-offset: 2px; }
</style>
