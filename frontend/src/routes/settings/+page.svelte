<script lang="ts">
  /*
   * Settings (#111): how the app works for you. Who you are lives in the profile.
   * A phone opens on an index that already says how each thing is set; each row leads to its own
   * page, with short cards by subject. A computer has the index on the left and one section at a
   * time. The address says which (#p-security), so links land on it and the browser's back works.
   * Every choice is saved by itself; the password, the email and deleting the account, with a button.
   */
  import { onMount, tick } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, API, ApiError } from '$lib/api';
  import { APP_NAME } from '$lib/brand';
  import BackLink from '$lib/components/BackLink.svelte';
  import ChatBoxPreview from '$lib/components/ChatBoxPreview.svelte';
  import CheckRow from '$lib/components/CheckRow.svelte';
  import CopyLink from '$lib/components/CopyLink.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Field from '$lib/components/Field.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import PasswordMeter from '$lib/components/PasswordMeter.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import PropsViewPreview from '$lib/components/PropsViewPreview.svelte';
  import PushSetup from '$lib/components/PushSetup.svelte';
  import Segmented from '$lib/components/Segmented.svelte';
  import TwoFactor from '$lib/components/TwoFactor.svelte';
  import { describeAgent } from '$lib/device';
  import { FormErrors } from '$lib/form-errors.svelte';
  import { errorMessage, formatDateTime, t } from '$lib/i18n/index.svelte';
  import { PROPS_VIEWS } from '$lib/propsview';
  import { currentSubscription, pushSupported } from '$lib/push';
  import { serialQueue } from '$lib/serial';
  import { loadMe, session, setMe } from '$lib/session.svelte';
  import { sectionOf, SECTIONS, type SectionId } from '$lib/settings';
  import { setUi, SKINS, ui, type UiPrefs } from '$lib/theme.svelte';

  // signing out (or deleting the account) empties the session a moment before this page goes away
  let last = session.me!;
  const me = $derived((last = session.me ?? last));

  // ---- which section
  const PHONE_QUERY = '(max-width: 899px)';
  let phone = $state(typeof matchMedia === 'function' && matchMedia(PHONE_QUERY).matches);
  const asked = $derived(sectionOf(page.url.hash));
  /** null: the index, on a phone */
  const current = $derived<SectionId | null>(asked ?? (phone ? null : 'appearance'));
  const INFO: Record<SectionId, { icon: string; title: string }> = {
    appearance: { icon: 'image', title: 'appearance.title' }, play: { icon: 'dice', title: 'appearance.play' },
    notifications: { icon: 'bell', title: 'profile.notifications' }, security: { icon: 'shield', title: 'profile.security' },
    invite: { icon: 'people', title: 'profile.invitations' }, data: { icon: 'download', title: 'profile.privacy' }
  };
  const GROUPS: { title: string; ids: SectionId[] }[] = [
    { title: 'settings.app', ids: ['appearance', 'play', 'notifications'] }, { title: 'settings.account', ids: ['security', 'invite', 'data'] }
  ];

  let heading = $state<HTMLElement>();
  let before: SectionId | null | undefined;
  $effect(() => {
    const now = current, hash = page.url.hash, was = before;
    before = now;
    if (was === now) return;
    error = null; saved = false;
    tick().then(() => requestAnimationFrame(() => {
      // an old link to a part of a section (#p-quiet) lands on that part
      const part = hash && hash !== `#p-${now}` ? document.getElementById(hash.slice(1)) : null;
      if (part) part.scrollIntoView({ block: 'start' });
      else if (was !== undefined || phone) scrollTo({ top: 0, behavior: 'instant' });
      // a phone changes the whole page: the focus goes with it, and back to its row on returning
      if (was === undefined || !phone) return;
      if (now) heading?.focus({ preventScroll: true });
      else document.getElementById(`row-${was}`)?.focus();
    }));
  });

  // ---- saving
  let error = $state<string | null>(null);
  let msg = $state<string | null>(null);
  let saved = $state(false);
  let timer: ReturnType<typeof setTimeout> | undefined;
  function tellSaved() { saved = true; clearTimeout(timer); timer = setTimeout(() => (saved = false), 3000); }
  /** in the order they were touched, so the last word on each thing is the last one said */
  const queue = serialQueue();
  async function save(job: () => Promise<unknown>): Promise<boolean> {
    error = null; msg = null;
    try { await queue.run(job); tellSaved(); return true; }
    catch (err) { error = errorMessage(err instanceof ApiError ? err.code : undefined); return false; }
  }
  async function set(patch: Partial<UiPrefs>) { if (await setUi(patch)) tellSaved(); }
  const patchMe = (body: Record<string, unknown>) => save(async () => setMe(await api('/me', { method: 'PATCH', body })));
  /** what needs its button: says what happened in a notice */
  async function run(fn: () => Promise<unknown>, ok?: string) {
    error = null; msg = null;
    try { await fn(); if (ok) msg = t(ok); }
    catch (err) { error = errorMessage(err instanceof ApiError ? err.code : undefined); }
  }
  /** a form of its own: what is wrong with a field goes under it, and the rest on top, as always */
  async function send(e: SubmitEvent, errors: FormErrors, fn: () => Promise<unknown>, ok?: string) {
    e.preventDefault();
    const form = e.currentTarget as HTMLFormElement;
    error = null; msg = null; errors.clear();
    try { await fn(); if (ok) msg = t(ok); }
    catch (err) { await errors.show(err, form); error = errors.top; }
  }

  // ---- appearance
  const SWATCH: Record<string, string[]> = {
    tradicional: ['#cdb98f', '#f6eedb', '#8c1c2c', '#1f3b7a'],
    casina: ['#e7e4dc', '#fbfaf6', '#36612f', '#1f5f7a'],
    burbuja: ['#ffe9f2', '#ffffff', '#b3125a', '#0b6f79'],
    rua: ['#e9edf3', '#ffffff', '#1c4b9b', '#f2c200']
  };
  /** each skin's name is written in its own display font, as a preview */
  const SKIN_FONT: Record<string, string> = {
    tradicional: "'Abril Fatface', serif", casina: "'Fraunces', serif",
    burbuja: "'Baloo 2', sans-serif", rua: "'Space Grotesk', sans-serif"
  };
  const opts = <const T extends string>(prefix: string, values: readonly T[]) => values.map((value) => ({ value, label: t(`${prefix}.${value}`) }));

  // ---- notices
  type Pref = { channel: string; kind: string; enabled: boolean };
  const NOTICES: { title: string; kinds: string[] }[] = [
    { title: 'notices.turns', kinds: ['your_turn', 'turn_reminder'] },
    { title: 'notices.game', kinds: ['game_started', 'game_finished', 'trade_offer', 'trade_result', 'auction_opened', 'auction_won', 'chat_mention'] },
    { title: 'notices.friends', kinds: ['game_invite', 'friend_request', 'friend_accepted', 'friend_invite'] },
    { title: 'notices.app', kinds: ['new_version'] }
  ];
  let prefs = $state<Pref[]>([]);
  const channels = $derived(me.email_available ? ['push', 'email'] : ['push']);
  const pref = (c: string, k: string) => prefs.find((p) => p.channel === c && p.kind === k);
  const count = (c: string, kinds: string[]) => kinds.filter((k) => pref(c, k)?.enabled).length;
  async function setPref(p: Pref, enabled: boolean) {
    p.enabled = enabled;
    const { channel, kind } = p;
    if (!(await save(() => api('/me/notifications', { method: 'PUT', body: { preferences: [{ channel, kind, enabled }] } })))) p.enabled = !enabled;
  }
  let pushOn = $state<boolean | null>(null);

  const toMin = (v: string) => { const [h, m] = v.split(':').map(Number); return h * 60 + m; };
  const toTime = (n: number | null) => (n == null ? '' : `${String(Math.floor(n / 60)).padStart(2, '0')}:${String(n % 60).padStart(2, '0')}`);
  const zones = (Intl as unknown as { supportedValuesOf?: (k: string) => string[] }).supportedValuesOf?.('timeZone') ?? ['Europe/Madrid', 'Atlantic/Canary', 'Europe/Lisbon', 'UTC'];
  const first = session.me!;
  let quietOn = $state(first.quiet_start != null);
  let quietFrom = $state(toTime(first.quiet_start ?? 23 * 60));
  let quietTo = $state(toTime(first.quiet_end ?? 8 * 60));
  let timezone = $state(first.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone || 'Europe/Madrid');
  function saveQuiet() {
    if (quietOn && (!quietFrom || !quietTo)) return; // half written
    patchMe(quietOn ? { quiet_start: toMin(quietFrom), quiet_end: toMin(quietTo), timezone } : { quiet_start: null, quiet_end: null, timezone });
  }
  const awayUntil = $derived(me.away_until && new Date(me.away_until + 'Z') > new Date() ? me.away_until : null);
  let awayOpen = $state(false);
  let awayDate = $state('');
  // holidays play your turns for you: ticking the box only asks until when, and the button starts them
  async function setAway(on: boolean) {
    awayOpen = on;
    if (!on && awayUntil) { awayDate = ''; await patchMe({ away_until: null }); }
  }
  const goAway = () => patchMe({ away_until: `${awayDate}T23:59:00` });

  // ---- account
  let sessions = $state<{ id: number; user_agent: string; last_used_at: string; current: boolean }[]>([]);
  let pw = $state({ current_password: '', new_password: '' });
  let em = $state({ current_password: '', new_email: '' });
  let del = $state('');
  const pwErrors = new FormErrors(['current_password', 'new_password'], { password: 'new_password' });
  const emErrors = new FormErrors(['current_password', 'email'], { new_email: 'email' });
  const delErrors = new FormErrors(['password'], { current_password: 'password' });
  let invite = $state<string | null>(null);
  const changePassword = (e: SubmitEvent) => send(e, pwErrors, async () => { await api('/me/password', { method: 'PUT', body: pw }); pw = { current_password: '', new_password: '' }; sessions = await api('/me/sessions'); }, 'profile.saved');
  const changeEmail = (e: SubmitEvent) => send(e, emErrors, async () => { await api('/me/email', { method: 'PUT', body: em }); if (!me.email_verified) await loadMe(); }, 'profile.email_change_sent');
  const resend = () => run(() => api('/me/resend-verification', { method: 'POST' }), 'welcome.verify_email');
  const closeOthers = () => run(async () => { await api('/me/sessions/close-others', { method: 'POST' }); sessions = sessions.filter((s) => s.current); }, 'profile.saved');
  const closeSession = (id: number) => run(async () => { await api(`/me/sessions/${id}`, { method: 'DELETE' }); sessions = sessions.filter((s) => s.id !== id); });
  const createInvite = () => run(async () => { invite = (await api('/invitations', { method: 'POST', body: { max_uses: 1, expires_days: 7 } })).link; });
  const deleteAccount = (e: SubmitEvent) => send(e, delErrors, async () => {
    await api('/me', { method: 'DELETE', body: { password: del } });
    setMe(null);
    alert(t('profile.deleted'));
    goto(`${base}/login`);
  });

  onMount(() => {
    const mq = matchMedia(PHONE_QUERY);
    const onMedia = () => (phone = mq.matches);
    mq.addEventListener('change', onMedia);
    api('/me/notifications').then((r) => (prefs = r.preferences)).catch(() => {});
    api('/me/sessions').then((r) => (sessions = r)).catch(() => {});
    return () => { mq.removeEventListener('change', onMedia); clearTimeout(timer); };
  });
  // asked again on coming back to the index: it may have just been switched on or off
  $effect(() => {
    if (current !== null) return;
    if (!session.me?.push_available || !pushSupported() || Notification.permission !== 'granted') pushOn = false;
    else currentSubscription().then((s) => (pushOn = !!s), () => (pushOn = false));
  });

  /** how each thing is set, under its name in the index */
  const summary = (id: SectionId): string => {
    if (id === 'appearance') return t('settings.sum.look', { theme: t(`theme.${ui.theme}`), text: t(`text.${ui.text}`).toLowerCase(), lang: t(`lang.${me.locale}`).toLowerCase() });
    if (id === 'play') return t(!ui.sound ? 'settings.sum.silent' : ui.music ? 'settings.sum.sound_music' : 'settings.sum.sound');
    if (id === 'notifications') {
      if (awayUntil) return t('settings.sum.away', { when: formatDateTime(awayUntil) });
      const push = pushOn === null ? '' : t(pushOn ? 'settings.sum.push_on' : 'settings.sum.push_off');
      const quiet = me.quiet_start != null ? t('settings.sum.quiet', { from: toTime(me.quiet_start), to: toTime(me.quiet_end) }) : '';
      return [push, quiet].filter(Boolean).join('. ');
    }
    if (id === 'security') return t(me.two_factor ? 'settings.sum.tfa' : me.email_available && me.two_factor_available ? 'settings.sum.security' : 'settings.sum.security_basic');
    return t(`settings.sum.${id}`);
  };
  const card = $derived(phone ? 'card stack' : 'stack');
</script>

<svelte:head><title>{current && phone ? t(INFO[current].title) : t('settings.title')} · {APP_NAME}</title></svelte:head>

{#snippet savedMark()}
  <span class="saved" role="status">{#if saved}<Icon name="check" />{t('settings.saved')}{/if}</span>
{/snippet}

{#snippet appearance()}
  <div class="{card} wide" id="p-theme">
    <h3>{t('appearance.theme')}</h3>
    <div class="skins" role="radiogroup" aria-label={t('appearance.theme')}>
      {#each SKINS as skin (skin)}
        <button type="button" role="radio" aria-checked={ui.theme === skin} class="skin plain" class:on={ui.theme === skin} onclick={() => set({ theme: skin })}>
          <span class="sw">{#each SWATCH[skin] as c (c)}<i style="background:{c}"></i>{/each}</span>
          <strong style="font-family: {SKIN_FONT[skin]}; font-size: 1.15em">{t(`theme.${skin}`)}</strong>
          <span class="muted small">{t(`theme.${skin}.desc`)}</span>
        </button>
      {/each}
    </div>
    <Segmented label={t('appearance.dark')} name="dark" value={ui.dark} onchange={(dark) => set({ dark })} options={opts('dark', ['auto', 'light', 'dark'])} />
  </div>
  <div class={card}>
    <h3>{t('settings.group.reading')}</h3>
    <Segmented label={t('appearance.text')} name="text" value={ui.text} onchange={(text) => set({ text })} options={opts('text', ['normal', 'large', 'xlarge'])}>
      {#snippet picture(size)}<span class="aa {size}" aria-hidden="true">Aa</span>{/snippet}
    </Segmented>
    <CheckRow label={t('appearance.contrast')} help={t('appearance.contrast_help')} checked={ui.contrast} onchange={(contrast) => set({ contrast })} />
    <CheckRow label={t('appearance.motion')} help={t('appearance.motion_help')} checked={ui.motion === 'reduced'} onchange={(on) => set({ motion: on ? 'reduced' : 'full' })} />
  </div>
  <div class={card} id="p-language">
    <h3>{t('settings.language')}</h3>
    <Segmented label={t('settings.language')} hideLabel name="locale" value={me.locale} onchange={(locale) => patchMe({ locale })} options={opts('lang', ['es', 'gl'])} />
  </div>
{/snippet}

{#snippet play()}
  <div class={card}>
    <h3>{t('settings.group.boards')}</h3>
    <CheckRow label={t('appearance.hide_adult')} help={t('appearance.hide_adult_help')} checked={ui.hide_adult} onchange={(hide_adult) => set({ hide_adult })} />
  </div>
  <div class={card}>
    <h3>{t('settings.group.pace')}</h3>
    <Segmented label={t('appearance.speed')} name="speed" value={ui.speed} onchange={(speed) => set({ speed })} options={opts('speed', ['normal', 'slow', 'step'])} />
    {#if ui.speed === 'step'}<p class="small muted">{t('speed.step_help')}</p>{/if}
    <CheckRow label={t('appearance.auto_end')} help={t('appearance.auto_end_help')} checked={ui.auto_end} onchange={(auto_end) => set({ auto_end })} />
  </div>
  <div class={card}>
    <h3>{t('settings.group.sound')}</h3>
    <CheckRow label={t('appearance.sound')} help={t('appearance.sound_help')} checked={ui.sound} onchange={(sound) => set({ sound })} />
    <!-- background music: off by default; its volume once it is on (saved when the slider is let go) -->
    <CheckRow label={t('appearance.music')} help={t('appearance.music_help')} checked={ui.music} onchange={(music) => set({ music })} />
    {#if ui.music}
      <div class="under">
        <label for="music-volume">{t('appearance.music_volume')}</label>
        <div class="volume">
          <input id="music-volume" type="range" min="0" max="100" step="5" value={ui.music_volume} aria-valuetext="{ui.music_volume} %"
            oninput={(e) => (ui.music_volume = Number(e.currentTarget.value))}
            onchange={(e) => set({ music_volume: Number(e.currentTarget.value) })} />
          <output for="music-volume" class="num">{ui.music_volume} %</output>
        </div>
        {#if !ui.sound}<p class="small muted">{t('appearance.music_needs_sound')}</p>{/if}
      </div>
    {/if}
    <CheckRow label={t('appearance.narrator')} help={t('appearance.narrator_help')} checked={ui.narrator} onchange={(narrator) => set({ narrator })} />
    {#if ui.narrator}
      <div class="under"><CheckRow label={t('appearance.narrator_voice')} checked={ui.narrator_voice} onchange={(narrator_voice) => set({ narrator_voice })} /></div>
    {/if}
  </div>
  <div class="{card} wide">
    <h3>{t('settings.group.props')}</h3>
    <Segmented label={t('appearance.props_view')} hideLabel name="props-view" min="130px" value={ui.props_view ?? 'list'} onchange={(props_view) => set({ props_view })} options={opts('props_view', PROPS_VIEWS)}>
      {#snippet picture(kind)}<PropsViewPreview {kind} />{/snippet}
    </Segmented>
  </div>
  <div class="{card} wide">
    <h3>{t('settings.group.chat')}</h3>
    <div class="pair">
      <Segmented label={t('appearance.chat_order')} name="chat-order" value={ui.chat_order} onchange={(chat_order) => set({ chat_order })} options={opts('chat_order', ['old_first', 'new_first'])} />
      <Segmented label={t('appearance.chat_box')} name="chat-box" min="130px" value={ui.chat_box ?? 'bar'} onchange={(chat_box) => set({ chat_box })} options={opts('chat_box', ['bar', 'card'])}>
        {#snippet picture(kind)}<ChatBoxPreview {kind} />{/snippet}
      </Segmented>
    </div>
  </div>
{/snippet}

{#snippet notifications()}
  <div class="{card} wide">
    <h3>{t('profile.this_device')}</h3>
    <PushSetup showInstructions={false} />
    {#if me.email_available && !me.email_verified}
      <p class="muted small">{t('profile.email_unverified')}</p>
      <button class="secondary small" onclick={resend}>{t('profile.resend')}</button>
    {/if}
  </div>
  <div class={card}>
    <h3>{t('settings.group.notices')}</h3>
    <div class="folds">
      {#each NOTICES as g, i (g.title)}
        <details open={i === 0}>
          <summary><span class="fold"><strong>{t(g.title)}</strong>
            {#if prefs.length}<span class="small muted">{me.email_available
              ? t('notices.count', { push: count('push', g.kinds), email: count('email', g.kinds) })
              : t('notices.count_push', { push: count('push', g.kinds), all: g.kinds.length })}</span>{/if}</span><Icon name="next" /></summary>
          <table class="prefs">
            <thead><tr><td></td>{#each channels as c (c)}<th scope="col">{t(`profile.channel.${c}`)}</th>{/each}</tr></thead>
            <tbody>
              {#each g.kinds as k (k)}
                <tr><th scope="row">{t(`profile.kind.${k}`)}</th>
                  {#each channels as c (c)}
                    {@const p = pref(c, k)}
                    <td>{#if p}<label class="tick"><input type="checkbox" checked={p.enabled} onchange={(e) => setPref(p, e.currentTarget.checked)} aria-label={`${t(`profile.kind.${k}`)}: ${t(`profile.channel.${c}`)}`} /></label>{/if}</td>
                  {/each}
                </tr>
              {/each}
            </tbody>
          </table>
        </details>
      {/each}
    </div>
    {#if me.email_available}<p class="muted small">{t('profile.notif_help')}</p>{/if}
  </div>
  <div class={card} id="p-quiet">
    <h3>{t('settings.group.quiet')}</h3>
    <CheckRow label={t('quiet.title')} help={t('quiet.help')} checked={quietOn} onchange={(on) => { quietOn = on; saveQuiet(); }} />
    {#if quietOn}
      <div class="under two">
        <label>{t('quiet.from')}<input type="time" bind:value={quietFrom} onchange={saveQuiet} /></label>
        <label>{t('quiet.to')}<input type="time" bind:value={quietTo} onchange={saveQuiet} /></label>
      </div>
    {/if}
    <label class="zone">{t('quiet.timezone')}
      <select bind:value={timezone} onchange={saveQuiet}>{#each zones as z (z)}<option value={z}>{z}</option>{/each}</select>
    </label>
    <div id="p-away" class="away">
      <CheckRow label={t('away.check')} help={t('away.help')} checked={!!awayUntil || awayOpen} onchange={setAway} />
      {#if awayUntil}
        <div class="notice">{t('away.on', { when: formatDateTime(awayUntil) })}</div>
      {:else if awayOpen}
        <div class="under stack">
          <label>{t('away.until')}<input type="date" bind:value={awayDate} min={new Date().toISOString().slice(0, 10)} /></label>
          <button class="secondary" disabled={!awayDate} onclick={goAway}>{t('away.start')}</button>
        </div>
      {/if}
    </div>
  </div>
{/snippet}

{#snippet security()}
  <form class={card} onsubmit={changePassword}>
    <h3>{t('profile.password')}</h3>
    <Field label={t('profile.current_password')} error={pwErrors.of('current_password')}>
      {#snippet children(a)}<input {...a} type="password" autocomplete="current-password" required bind:value={pw.current_password} />{/snippet}
    </Field>
    <Field label={t('profile.new_password')} error={pwErrors.of('new_password')}>
      {#snippet children(a)}<input {...a} type="password" autocomplete="new-password" minlength="10" required bind:value={pw.new_password} />{/snippet}
      {#snippet after()}<PasswordMeter password={pw.new_password} />{/snippet}
    </Field>
    <button class="secondary">{t('profile.change_password')}</button>
  </form>
  {#if me.email_available}
    <form class={card} onsubmit={changeEmail}>
      <h3>{t('profile.email')}</h3>
      <p class="muted small mail">{t('profile.email_now', { email: me.email })}</p>
      <Field label={t('profile.new_email')} error={emErrors.of('email')}>
        {#snippet children(a)}<input {...a} type="email" autocomplete="email" required bind:value={em.new_email} />{/snippet}
      </Field>
      <Field label={t('profile.current_password')} error={emErrors.of('current_password')}>
        {#snippet children(a)}<input {...a} type="password" autocomplete="current-password" required bind:value={em.current_password} />{/snippet}
      </Field>
      <button class="secondary">{t('profile.change_email')}</button>
    </form>
  {/if}
  {#if me.two_factor_available}<div class={card}><TwoFactor /></div>{/if}
  <div class={card}>
    <h3>{t('profile.sessions')}</h3>
    <ul class="sessions">
      {#each sessions as s (s.id)}
        <li>
          <span class="small">{describeAgent(s.user_agent)} · {formatDateTime(s.last_used_at)}{' '}{#if s.current}<span class="badge">{t('profile.current_session')}</span>{/if}</span>
          {#if !s.current}<button class="quiet danger small" onclick={() => closeSession(s.id)}><Icon name="alert" />{t('profile.close_session')}</button>{/if}
        </li>
      {/each}
    </ul>
    {#if sessions.length > 1}<button class="secondary" onclick={closeOthers}>{t('profile.close_others')}</button>{/if}
  </div>
{/snippet}

{#snippet inviting()}
  <div class="{card} wide">
    <p>{t('profile.invite_help')}</p>
    <div><button class="secondary" onclick={createInvite}>{t('lobby.create_invite')}</button></div>
    {#if invite}<CopyLink value={invite} label={t('admin.link')} autocopy />{/if}
  </div>
{/snippet}

{#snippet data()}
  <div class={card}>
    <h3>{t('settings.group.copy')}</h3>
    <p class="muted small">{t('profile.export_help')}</p>
    <div><a class="btn secondary" href="{API}/me/export" download><Icon name="download" /> {t('profile.export')}</a></div>
  </div>
  <form class={card} onsubmit={deleteAccount}>
    <h3>{t('profile.delete')}</h3>
    <p class="muted small">{t('profile.delete_help')}</p>
    <Field label={t('profile.delete_confirm')} error={delErrors.of('password')}>
      {#snippet children(a)}<input {...a} type="password" autocomplete="current-password" bind:value={del} />{/snippet}
    </Field>
    <div><button class="quiet danger" disabled={!del}><Icon name="alert" />{t('profile.delete')}</button></div>
  </form>
{/snippet}

{#snippet section(id: SectionId)}
  {#if id === 'appearance'}{@render appearance()}
  {:else if id === 'play'}{@render play()}
  {:else if id === 'notifications'}{@render notifications()}
  {:else if id === 'security'}{@render security()}
  {:else if id === 'invite'}{@render inviting()}
  {:else}{@render data()}{/if}
{/snippet}

<div class="container stack settings">
  {#if phone && current}
    <BackLink to={{ path: '/settings', label: 'nav.settings' }} />
    <div class="top"><h1 tabindex="-1" bind:this={heading}>{t(INFO[current].title)}</h1>{@render savedMark()}</div>
    <ErrorBox message={error} />
    {#if msg}<div class="notice" role="status">{msg}</div>{/if}
    <section class="cards" id="p-{current}">{@render section(current)}</section>
  {:else if phone}
    <BackLink />
    <h1>{t('settings.title')}</h1>
    <nav class="index" aria-label={t('settings.sections')}>
      <a class="card go" href="{base}/profile">
        <Piece piece={me.piece} color={me.avatar_color} size={46} ring />
        <span class="go-txt"><strong>{me.display_name}</strong><span class="small muted">{t('settings.profile_row')}</span></span><Icon name="next" />
      </a>
      {#each GROUPS as g (g.title)}
        <h2 class="group">{t(g.title)}</h2>
        <ul class="card">
          {#each g.ids as id (id)}
            <li><a class="go" id="row-{id}" href="#p-{id}">
              <span class="ico"><Icon name={INFO[id].icon} size="1.4em" /></span>
              <span class="go-txt"><strong>{t(INFO[id].title)}</strong><span class="small muted">{summary(id)}</span></span><Icon name="next" />
            </a></li>
          {/each}
        </ul>
      {/each}
    </nav>
  {:else}
    <BackLink />
    <h1>{t('settings.title')}</h1>
    <div class="desk">
      <nav class="side" aria-label={t('settings.sections')}>
        {#each SECTIONS as id (id)}
          <a href="#p-{id}" aria-current={current === id ? 'true' : undefined}><Icon name={INFO[id].icon} size="1.2em" />{t(INFO[id].title)}</a>
        {/each}
      </nav>
      {#if current}
        <section class="card sec" id="p-{current}">
          <div class="top"><h2>{t(INFO[current].title)}</h2>{@render savedMark()}</div>
          <ErrorBox message={error} />
          {#if msg}<div class="notice" role="status">{msg}</div>{/if}
          <div class="grid">{@render section(current)}</div>
        </section>
      {/if}
    </div>
  {/if}
</div>

<style>
  .settings { max-width: 720px; }
  .settings p { margin-bottom: 0; }
  /* under the header and the title when a link lands on it */
  [id^='p-'] { scroll-margin-top: calc(var(--top-chrome, 64px) + 80px); }
  h1:focus { outline: none; }
  h3 { margin: 0; font-size: 1.15rem; }
  .top { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 32px; }
  .top :is(h1, h2) { margin: 0; }
  .saved { display: inline-flex; align-items: center; gap: 6px; font-weight: 700; color: var(--text); white-space: nowrap; }
  .saved :global(.icon) { color: var(--good); }

  /* a phone: the index… */
  .index { display: grid; gap: 14px; }
  .index ul { list-style: none; margin: 0; padding: 4px 16px; }
  .index li + li { border-top: 1px solid var(--line); }
  .group { font-family: var(--btn-font, inherit); font-size: 0.95rem; letter-spacing: 0.04em; text-transform: uppercase; margin: 6px 2px -6px; }
  .go { display: flex; align-items: center; gap: 14px; min-height: 64px; padding: 8px 0; color: var(--text); text-decoration: none; }
  .go.card { padding: 12px 16px; }
  .go > :global(svg) { flex: none; }
  .go-txt { flex: 1; display: grid; gap: 2px; min-width: 0; overflow-wrap: anywhere; line-height: 1.3; }
  .ico { flex: none; display: grid; place-items: center; width: 42px; height: 42px; border: 1.5px solid var(--control); border-radius: var(--radius-sm); background: var(--surface-2); }
  .go:focus-visible, .side a:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
  /* …and a section, in cards */
  .cards { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); }

  /* a computer */
  @media (min-width: 900px) {
    .settings { max-width: 1080px; }
    .desk { display: grid; grid-template-columns: 220px minmax(0, 1fr); gap: 24px; align-items: start; }
    .side { position: sticky; top: calc(var(--top-chrome, 64px) + 12px); display: grid; gap: 4px; }
    .side a { display: flex; align-items: center; gap: 10px; min-height: 46px; padding: 8px 14px; border-radius: var(--radius-sm); color: var(--text); text-decoration: none; font-weight: 700; }
    .side a:hover { background: color-mix(in srgb, var(--surface) 55%, transparent); }
    /* the open one: a bar on its left and its own background, not only a colour */
    .side a[aria-current] { background: var(--surface); box-shadow: inset 4px 0 0 var(--accent); }
    .sec { display: grid; gap: 16px; min-width: 0; }
    .grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px 28px; align-items: start; }
    .grid > :global(*) { min-width: 0; }
    .grid > .wide { grid-column: 1 / -1; }
  }

  .skins { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 8px; }
  .skin { display: grid; gap: 4px; justify-items: start; text-align: left; padding: 10px; border-radius: var(--radius-sm); border: 2px solid var(--line); background: var(--surface-2); color: var(--text); }
  .skin.on { border-color: var(--accent); }
  .sw { display: flex; gap: 3px; }
  .sw i { width: 18px; height: 18px; border-radius: 5px; border: 1px solid var(--line); }
  .aa { line-height: 1.6rem; font-size: 1rem; }
  .aa.large { font-size: 1.25rem; }
  .aa.xlarge { font-size: 1.5rem; }

  /* what depends on the box above it, in line with its text */
  .under { margin-left: 36px; }
  .volume { display: flex; align-items: center; gap: 12px; }
  .volume input { flex: 1; min-width: 0; margin: 0; border: 0; background: none; }
  .volume output { min-width: 4.5ch; text-align: right; }
  .two { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(120px, 100%), 1fr)); gap: 10px; }
  .pair { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(280px, 100%), 1fr)); gap: 16px 28px; align-items: start; }
  .away { border-top: 1px solid var(--line); padding-top: 12px; display: grid; gap: 10px; }

  .folds details + details { border-top: 1px solid var(--line); }
  .folds summary { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 52px; padding: 6px 0; cursor: pointer; list-style: none; }
  .folds summary::-webkit-details-marker { display: none; }
  .folds summary > :global(svg) { flex: none; transition: transform 0.15s; }
  .folds details[open] > summary > :global(svg) { transform: rotate(90deg); }
  .fold { display: grid; gap: 2px; }
  .prefs { width: 100%; border-collapse: collapse; margin-bottom: 8px; }
  .prefs :is(td, th) { padding: 0 2px; border-top: 1px solid var(--line); text-align: center; }
  .prefs thead :is(td, th) { border-top: 0; font-size: 0.9rem; }
  .prefs tbody th { text-align: left; font-weight: 400; padding: 6px 8px 6px 0; }
  .prefs :is(td, th):not(:first-child) { width: 56px; }
  .tick { display: grid; place-items: center; min-height: 44px; cursor: pointer; }
  .tick input { width: 24px; height: 24px; margin: 0; }

  .sessions { list-style: none; padding: 0; margin-bottom: 0; display: grid; gap: 10px; }
  .sessions li { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
  .mail { overflow-wrap: anywhere; }
  .badge { white-space: nowrap; }
</style>
