<script lang="ts">
  import Icon from '$lib/components/Icon.svelte';
  import { APP_NAME } from '$lib/brand';
  import CopyLink from '$lib/components/CopyLink.svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import { formatDateTime, t } from '$lib/i18n/index.svelte';
  import { session } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';

  /* Admin panel (issue #33): summary, games (#116), accounts and invitations. Only for is_admin accounts. */
  type Overview = {
    version: string; migration: string | null;
    users: { total: number; verified: number; active_7d: number; new_7d: number; disabled: number };
    games: { lobby: number; active: number; finished: number; abandoned: number };
    worker: { overdue_turns: number; stuck_notifications: number; last_notification_sent_at: string | null };
    last_24h: { failed_notifications: number; failed_logins: number };
    access_requests: { pending: number };
  };
  type AccessRow = { id: number; email: string; display_name: string; locale: 'es' | 'gl'; status: 'pending' | 'approved' | 'declined';
    created_at: string; confirmed_at: string | null; decided_at: string | null; registered: boolean; mail_pending: boolean };
  type UserRow = { id: number; display_name: string; email: string; is_admin: boolean; verified: boolean; disabled: boolean;
    created_at: string; last_seen_at: string | null; games: number; two_factor: boolean };
  type Invite = { code: string; link: string; uses: number; max_uses: number; expires_at: string; created_by: string | null; created_at: string };

  type GameRow = { id: string; name: string; status: string; board_colors: string[];
    players: { name: string; piece: string | null; status: string; color: string }[];
    round: number | null; current_player: string | null; turn_deadline: string | null; created_at: string;
    finished_at: string | null; last_activity_at: string; archived_at: string | null; winner: string | null;
    stuck: 'overdue' | 'idle' | null };
  const FILTERS = ['active', 'stuck', 'lobby', 'finished', 'abandoned', 'archived'] as const;
  type Filter = (typeof FILTERS)[number];

  const TABS = ['summary', 'requests', 'games', 'users', 'invites'] as const;
  type Tab = (typeof TABS)[number];
  // the tab and the games filter live in the address, so «back» from a game lands in the same place
  const fromUrl = (key: string, list: readonly string[], fallback: string) => {
    const v = page.url.searchParams.get(key);
    return v && list.includes(v) ? v : fallback;
  };
  let tab = $state<Tab>(fromUrl('tab', TABS, 'summary') as Tab);
  let filter = $state<Filter>(fromUrl('filter', FILTERS, 'active') as Filter);
  let gameRows = $state<GameRow[]>([]);
  let counts = $state<Record<Filter, number> | null>(null);
  let more = $state(false);
  let overview = $state<Overview | null>(null);
  let users = $state<UserRow[]>([]);
  let invites = $state<Invite[]>([]);
  let q = $state('');
  let error = $state<string | null>(null);
  let newInvite = $state({ max_uses: 5, expires_days: 7 });
  let requests = $state<{ pending: AccessRow[]; decided: AccessRow[] } | null>(null);
  let deciding = $state<number | null>(null);

  async function load() {
    try {
      [overview, users, invites] = await Promise.all([
        api<Overview>('/admin/overview'), api<UserRow[]>(`/admin/users?q=${encodeURIComponent(q)}`), api<Invite[]>('/admin/invitations')
      ]);
    } catch {
      error = t('err.generic');
    }
  }
  // two-step verification is mandatory for the administration (#129): nothing loads without it
  const canAdmin = $derived(!!session.me?.is_admin && !session.me.two_factor_required);
  $effect(() => { if (canAdmin) load(); });
  $effect(() => { if (canAdmin && tab === 'games') loadGames(filter); });
  $effect(() => { if (canAdmin && tab === 'requests') loadRequests(); });

  /* waiting list (#27): confirmed requests, oldest first */
  async function loadRequests() {
    try {
      requests = await api('/admin/access-requests');
      if (overview) overview.access_requests.pending = requests!.pending.length;
    } catch {
      error = t('err.generic');
    }
  }
  async function decide(r: AccessRow, how: 'approve' | 'decline') {
    const ok = await askConfirm(how === 'approve'
      ? { title: t('admin.req.approve_title', { name: r.display_name }), body: t('admin.req.approve_body', { email: r.email }), confirm: t('admin.req.approve') }
      : { title: t('admin.req.decline_title', { name: r.display_name }), body: t('admin.req.decline_body'), confirm: t('admin.req.decline'), danger: true });
    if (!ok) return;
    deciding = r.id;
    try {
      await api(`/admin/access-requests/${r.id}/${how}`, { method: 'POST' });
      toast(how === 'approve' ? t('admin.req.approved_toast', { name: r.display_name }) : t('admin.req.declined_toast'));
    } catch {
      error = t('err.generic');
    } finally {
      deciding = null;
    }
    await loadRequests();
  }
  const langName = (l: string) => t(`lang.${l === 'gl' ? 'gl' : 'es'}`);

  function show(next: Tab, nextFilter: Filter = filter) {
    // never show the rows of the previous filter under the new one, not even for a moment
    if (nextFilter !== filter) { gameRows = []; more = false; }
    tab = next;
    filter = nextFilter;
    const params = new URLSearchParams({ tab: next, ...(next === 'games' ? { filter: nextFilter } : {}) });
    goto(`?${params}`, { replaceState: true, keepFocus: true, noScroll: true });
  }
  async function loadGames(which: Filter, append = false) {
    try {
      const r = await api<{ counts: Record<Filter, number>; games: GameRow[]; more: boolean }>(
        `/admin/games?filter=${which}&offset=${append ? gameRows.length : 0}`);
      if (which !== filter) return;  // another filter was chosen meanwhile
      counts = r.counts;
      gameRows = append ? [...gameRows, ...r.games] : r.games;
      more = r.more;
    } catch {
      error = t('err.generic');
    }
  }
  function gameLine(g: GameRow): string {
    if (g.archived_at) return t('admin.g.archived_on', { when: formatDateTime(g.archived_at) });
    if (g.status === 'active') {
      if (!g.current_player) return '';
      const when = formatDateTime(g.turn_deadline);
      return g.stuck === 'overdue' ? t('admin.g.overdue', { who: g.current_player, when })
        : t('admin.g.turn', { who: g.current_player, when });
    }
    if (g.status === 'finished') return g.winner ? t('admin.g.won', { who: g.winner, when: formatDateTime(g.finished_at) }) : '';
    return t('admin.g.created', { when: formatDateTime(g.created_at) });
  }
  async function search(e: Event) { e.preventDefault(); users = await api<UserRow[]>(`/admin/users?q=${encodeURIComponent(q)}`); }
  async function toggle(u: UserRow) {
    if (!u.disabled && !(await askConfirm({ title: t('admin.disable_title', { name: u.display_name }), body: t('admin.disable_body'), confirm: t('admin.disable') }))) return;
    await api(`/admin/users/${u.id}/${u.disabled ? 'enable' : 'disable'}`, { method: 'POST' });
    await load();
  }
  async function resetTwoFactor(u: UserRow) {
    if (!(await askConfirm({ title: t('admin.tfa_reset_title', { name: u.display_name }), body: t('admin.tfa_reset_body'),
      confirm: t('admin.tfa_reset'), danger: true }))) return;
    await api(`/admin/users/${u.id}/two-factor-reset`, { method: 'POST' });
    await load();
  }
  async function createInvite(e: Event) {
    e.preventDefault();
    await api('/invitations', { method: 'POST', body: newInvite });
    invites = await api<Invite[]>('/admin/invitations');
  }
</script>

<svelte:head><title>{t('admin.title')} · {APP_NAME}</title></svelte:head>

<div class="container stack" style="max-width: 900px">
  <h1>{t('admin.title')}</h1>
  {#if !session.me?.is_admin}
    <p class="card">{t('admin.only')}</p>
  {:else if session.me.two_factor_required}
    <div class="card stack tfa-needed">
      <h2><svg width="24" height="24" aria-hidden="true"><use href="#i-shield" /></svg>{t('admin.tfa_needed_title')}</h2>
      <p>{t('admin.tfa_needed')}</p>
      <a class="btn" href="{base}/settings#p-security">{t('admin.tfa_needed_go')}</a>
    </div>
  {:else}
    {#if error}<p class="error">{error}</p>{/if}
    <div class="seg" role="tablist" aria-label={t('admin.title')}>
      {#each TABS as key (key)}
        <button role="tab" aria-selected={tab === key} class:on={tab === key} class:ticked={tab === key} onclick={() => show(key)}>{t(`admin.tab.${key}`)}{#if key === 'requests' && overview?.access_requests.pending} <span class="count alert">{overview.access_requests.pending}</span>{/if}</button>
      {/each}
    </div>

    {#if tab === 'summary' && overview}
      <section class="card stack" aria-label={t('admin.tab.summary')}>
        <p>{t('admin.s_users', overview.users)}</p>
        <p>{t('admin.s_games', overview.games)}</p>
        {#if overview.access_requests.pending}
          <p><button class="link" onclick={() => show('requests')}>{t('admin.s_requests', { n: overview.access_requests.pending })}</button></p>
        {/if}
        <p class:warn={overview.worker.overdue_turns || overview.worker.stuck_notifications}>
          {#if overview.worker.overdue_turns || overview.worker.stuck_notifications}<Icon name="alert" />{/if}
          {overview.worker.overdue_turns || overview.worker.stuck_notifications ? t('admin.s_worker_bad', overview.worker) : t('admin.s_worker_ok')}
          {#if overview.worker.last_notification_sent_at}{t('admin.s_last_notice', { when: formatDateTime(overview.worker.last_notification_sent_at) })}{/if}
        </p>
        {#if overview.worker.overdue_turns}
          <p><button class="small secondary" onclick={() => show('games', 'stuck')}>{t('admin.g.see_stuck')}</button></p>
        {/if}
        <p>{t('admin.s_24h', overview.last_24h)}</p>
        <p class="muted small">{t('admin.s_version', { v: overview.version, m: overview.migration ?? '—' })}</p>
      </section>
    {:else if tab === 'requests'}
      <section class="card stack" aria-labelledby="req-title">
        <h2 id="req-title" class="sub">{t('admin.req.title')}</h2>
        <p class="muted small">{t('admin.req.help')}</p>
        {#if !requests}
          <p class="muted">{t('common.loading')}</p>
        {:else if requests.pending.length === 0}
          <p class="muted">{t('admin.req.none')}</p>
        {:else}
          <ul class="rows">
            {#each requests.pending as r (r.id)}
              <li>
                <div class="who">
                  <strong>{r.display_name}</strong>
                  <span class="muted small">{r.email} · {langName(r.locale)} · {formatDateTime(r.confirmed_at ?? r.created_at)}</span>
                </div>
                <div class="row user-actions">
                  <button class="small" disabled={deciding === r.id} onclick={() => decide(r, 'approve')}>{t('admin.req.approve')}</button>
                  <button class="small secondary" disabled={deciding === r.id} onclick={() => decide(r, 'decline')}>{t('admin.req.decline')}</button>
                </div>
              </li>
            {/each}
          </ul>
        {/if}
      </section>
      {#if requests?.decided.length}
        <section class="card stack" aria-labelledby="req-decided">
          <h2 id="req-decided" class="sub">{t('admin.req.decided')}</h2>
          <ul class="rows">
            {#each requests.decided as r (r.id)}
              <li>
                <div class="who">
                  <span><strong>{r.display_name}</strong> <span class="badge">{t(`admin.req.status_${r.status}`)}</span>{#if r.registered} <span class="badge">{t('admin.req.registered')}</span>{/if}</span>
                  <span class="muted small">{r.email} · {formatDateTime(r.decided_at)}{r.mail_pending ? ` · ${t('admin.req.mail_pending')}` : ''}</span>
                </div>
                {#if r.status === 'declined'}
                  <button class="small secondary" disabled={deciding === r.id} onclick={() => decide(r, 'approve')}>{t('admin.req.approve')}</button>
                {/if}
              </li>
            {/each}
          </ul>
        </section>
      {/if}
    {:else if tab === 'games'}
      <section class="card stack" aria-label={t('admin.tab.games')}>
        <div class="seg filters" role="group" aria-label={t('admin.g.filters')}>
          {#each FILTERS as f (f)}
            <button aria-pressed={filter === f} class:on={filter === f} onclick={() => show('games', f)}>
              {t(`admin.g.filter.${f}`)}{#if counts} <span class="count" class:alert={f === 'stuck' && counts.stuck > 0}>{counts[f]}</span>{/if}
            </button>
          {/each}
        </div>
        {#if counts && gameRows.length === 0 && counts[filter] === 0}
          <p class="muted">{t('admin.g.empty')}</p>
        {/if}
        <ul class="rows">
          {#each gameRows as g (g.id)}
            <li>
              <div class="who">
                <span>
                  <span class="dots" aria-hidden="true">{#each g.board_colors.slice(0, 4) as c, i (i)}<i style:background={c}></i>{/each}</span>
                  <strong>{g.name}</strong>
                  {#if g.stuck}<span class="badge bad"><Icon name="alert" /> {t('admin.g.stuck')}</span>{/if}
                </span>
                <span class="muted small">
                  {g.players.map((p) => p.name).join(' · ')}{#if g.round && g.status === 'active'} · {t('admin.g.round', { n: g.round })}{/if}
                </span>
                {#if gameLine(g)}<span class="small" class:warn={g.stuck === 'overdue'}>{gameLine(g)}</span>{/if}
                {#if g.status === 'active'}
                  <span class="small" class:warn={g.stuck === 'idle'}>{g.stuck === 'idle' ? t('admin.g.idle') : t('admin.g.last', { when: formatDateTime(g.last_activity_at) })}</span>
                {/if}
              </div>
              <a class="btn small secondary" href="{base}/games/{g.id}?admin" aria-label={t('admin.g.watch_label', { name: g.name })}>{t('admin.g.watch')}</a>
            </li>
          {/each}
        </ul>
        {#if more}<button class="secondary" onclick={() => loadGames(filter, true)}>{t('admin.g.more')}</button>{/if}
      </section>
    {:else if tab === 'users'}
      <section class="card stack" aria-label={t('admin.tab.users')}>
        <form class="row" onsubmit={search}>
          <label class="grow">{t('admin.search')}<input type="search" bind:value={q} /></label>
          <button type="submit" class="secondary">{t('admin.search_btn')}</button>
        </form>
        <ul class="rows">
          {#each users as u (u.id)}
            <li>
              <div class="who">
                <span><strong>{u.display_name}</strong>{#if u.is_admin} <span class="badge">{t('admin.admin')}</span>{/if}{#if u.disabled} <span class="badge">{t('admin.disabled')}</span>{/if}{#if u.two_factor} <span class="badge">{t('admin.tfa_badge')}</span>{/if}</span>
                <span class="muted small">{u.email} · {t('admin.user_meta', { games: u.games, when: u.last_seen_at ? formatDateTime(u.last_seen_at) : t('admin.never') })}{u.verified ? '' : ` · ${t('admin.unverified')}`}</span>
              </div>
              {#if u.id !== session.me?.id && (!u.is_admin || u.two_factor)}
                <div class="row user-actions">
                  {#if u.two_factor}<button class="small secondary" onclick={() => resetTwoFactor(u)}>{t('admin.tfa_reset')}</button>{/if}
                  {#if !u.is_admin}<button class="small secondary" onclick={() => toggle(u)}>{u.disabled ? t('admin.enable') : t('admin.disable')}</button>{/if}
                </div>
              {/if}
            </li>
          {/each}
        </ul>
      </section>
    {:else if tab === 'invites'}
      <section class="card stack" aria-label={t('admin.tab.invites')}>
        <form class="row" onsubmit={createInvite}>
          <label>{t('admin.uses')}<input type="number" min="1" max="50" bind:value={newInvite.max_uses} /></label>
          <label>{t('admin.days')}<input type="number" min="1" max="30" bind:value={newInvite.expires_days} /></label>
          <button type="submit">{t('lobby.create_invite')}</button>
        </form>
        <ul class="rows">
          {#each invites as i (i.code)}
            <li>
              <div class="who">
                <CopyLink value={i.link} label={t('admin.link')} hideLabel />
                <span class="muted small">{t('admin.invite_meta', { uses: i.uses, max: i.max_uses, who: i.created_by ?? '—', when: formatDateTime(i.expires_at) })}</span>
              </div>
            </li>
          {/each}
        </ul>
      </section>
    {/if}
  {/if}
</div>

<style>
  .seg { display: flex; gap: 6px; flex-wrap: wrap; }
  .seg button { min-height: 44px; padding: 6px 14px; border-radius: var(--radius-choice); background: var(--surface); color: var(--text); border: 1px solid var(--line); box-shadow: none; }
  .seg button.on { background: var(--text); color: var(--bg); }
  .rows { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
  .rows li { display: flex; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px solid var(--line); }
  .who { flex: 1; min-width: 0; display: grid; gap: 2px; overflow-wrap: anywhere; }
  .user-actions { gap: 6px; justify-content: flex-end; }
  .tfa-needed h2 { margin: 0; display: flex; align-items: center; gap: 8px; }
  .tfa-needed .btn { justify-self: start; }
  .grow { flex: 1; }
  .warn { color: var(--bad); font-weight: 700; }
  .filters button { min-height: 40px; padding: 4px 12px; }
  .count { font-variant-numeric: tabular-nums; opacity: .8; }
  .count.alert { color: var(--bad); font-weight: 700; opacity: 1; }
  .on .count.alert { color: inherit; }
  .badge.bad { color: var(--bad); border-color: var(--bad); }
  .dots { display: inline-flex; gap: 2px; margin-right: 6px; vertical-align: middle; }
  .dots i { width: 8px; height: 8px; border-radius: 50%; display: block; }
  section p { margin: 0; }
  h2.sub { margin: 0; font-size: 1.1rem; }
</style>
