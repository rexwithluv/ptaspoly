<script lang="ts">
  import BackLink from '$lib/components/BackLink.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import { APP_NAME } from '$lib/brand';
  import ChatImage from '$lib/components/ChatImage.svelte';
  import CopyLink from '$lib/components/CopyLink.svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import { errorMessage, formatDateTime, t } from '$lib/i18n/index.svelte';
  import { session } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';

  /* Admin panel (issue #33): summary, games (#116), reports (#130), accounts and invitations. Only for is_admin accounts. */
  type Overview = {
    version: string; migration: string | null;
    users: { total: number; verified: number; active_7d: number; new_7d: number; disabled: number };
    games: { lobby: number; active: number; finished: number; abandoned: number };
    worker: { overdue_turns: number; stuck_notifications: number; last_notification_sent_at: string | null };
    last_24h: { failed_notifications: number; failed_logins: number };
    access_requests: { pending: number };
    reports?: { open: number };
  };
  type AccessRow = { id: number; email: string; display_name: string; locale: 'es' | 'gl'; status: 'pending' | 'approved' | 'declined';
    created_at: string; confirmed_at: string | null; decided_at: string | null; registered: boolean; mail_pending: boolean };
  type UserRow = { id: number; display_name: string; email: string; is_admin: boolean; verified: boolean; disabled: boolean;
    created_at: string; last_seen_at: string | null; games: number; two_factor: boolean };
  type Invite = { code: string; link: string; uses: number; max_uses: number; expires_at: string; created_by: string | null; created_at: string };

  type GameRow = { id: string; name: string; status: string; board_colors: string[];
    players: { name: string; piece: string | null; status: string; color: string; bot?: boolean }[];
    round: number | null; current_player: string | null; turn_deadline: string | null; created_at: string;
    finished_at: string | null; last_activity_at: string; archived_at: string | null; winner: string | null;
    stuck: 'overdue' | 'idle' | null; autopilot_after_timeout: boolean };
  const FILTERS = ['active', 'stuck', 'lobby', 'finished', 'abandoned', 'archived'] as const;
  type Filter = (typeof FILTERS)[number];

  /* reports (#130): what someone reported (a chat message or a person) and what was done about it */
  type ReportPerson = { id: number; name: string; username: string | null; disabled: boolean; is_admin: boolean } | null;
  type ReportRow = {
    id: number; kind: 'wall_message' | 'user'; target_id: number; reason: string; details: string | null;
    status: ReportStatus; created_at: string; reporter: ReportPerson; reported: ReportPerson; other_reports_about_them: number;
    message: { id: number; text: string | null; game_id: string | null; game_name: string | null; author: string | null;
      exists: boolean; deleted: boolean; hidden: boolean; image?: { width: number; height: number; type: string; expired: boolean } | null } | null;
    resolved_by: string | null; resolved_at: string | null; action: string | null;
  };
  const REPORT_FILTERS = ['open', 'resolved', 'dismissed', 'all'] as const;
  type ReportFilter = (typeof REPORT_FILTERS)[number];
  type ReportStatus = Exclude<ReportFilter, 'all'>;
  /** what can be said was done when resolving by hand (hiding and disabling resolve on their own) */
  const RESOLVE_ACTIONS = ['none', 'warned', 'other'] as const;

  const TABS = ['summary', 'requests', 'reports', 'games', 'users', 'invites'] as const;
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
  // a table of accounts on a wide screen, the list on a phone (#100)
  let wide = $state(false);
  $effect(() => {
    const mq = matchMedia('(min-width: 1000px)');
    const set = () => (wide = mq.matches);
    set();
    mq.addEventListener('change', set);
    return () => mq.removeEventListener('change', set);
  });
  let invites = $state<Invite[]>([]);
  let q = $state('');
  let error = $state<string | null>(null);
  let newInvite = $state({ max_uses: 5, expires_days: 7 });
  let requests = $state<{ pending: AccessRow[]; decided: AccessRow[] } | null>(null);
  let deciding = $state<number | null>(null);
  let reportFilter = $state<ReportFilter>(fromUrl('status', REPORT_FILTERS, 'open') as ReportFilter);
  let reports = $state<ReportRow[]>([]);
  let reportCounts = $state<Record<ReportStatus, number> | null>(null);
  let moreReports = $state(false);
  let actionFor = $state<Record<number, string>>({});
  let working = $state<number | null>(null);
  const reportCount = (f: ReportFilter) => reportCounts
    ? (f === 'all' ? reportCounts.open + reportCounts.resolved + reportCounts.dismissed : reportCounts[f]) : 0;
  const openReports = $derived(reportCounts?.open ?? overview?.reports?.open ?? 0);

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
  $effect(() => { if (canAdmin && tab === 'reports') loadReports(reportFilter); });

  async function loadReports(which: ReportFilter, append = false) {
    try {
      const r = await api<{ counts: Record<ReportStatus, number>; reports: ReportRow[]; more: boolean }>(
        `/admin/reports?status=${which}&offset=${append ? reports.length : 0}`);
      if (which !== reportFilter) return;  // another filter was chosen meanwhile
      reportCounts = r.counts;
      if (overview) overview.reports = { open: r.counts.open };
      reports = append ? [...reports, ...r.reports] : r.reports;
      moreReports = r.more;
    } catch {
      error = t('err.generic');
    }
  }
  const personName = (p: ReportPerson) => p ? `${p.name}${p.username ? ` (@${p.username})` : ''}` : t('admin.rep.gone_account');
  /** one moderation step, then the list again (hiding a message resolves its reports, so it may leave this filter) */
  async function moderate(r: ReportRow, path: string, body: unknown, done: string, method = 'POST') {
    working = r.id;
    try {
      await api(path, { method, body });
      toast(done, 'good');
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
    } finally {
      working = null;
    }
    await loadReports(reportFilter);
  }
  async function toggleHidden(r: ReportRow) {
    const m = r.message!;
    if (m.hidden) return moderate(r, `/admin/messages/${m.id}/unhide`, undefined, t('admin.rep.unhidden_toast'));
    if (!(await askConfirm({ title: t('admin.rep.hide_title'), body: t('admin.rep.hide_body'), confirm: t('admin.rep.hide'), danger: true }))) return;
    await moderate(r, `/admin/messages/${m.id}/hide`, undefined, t('admin.rep.hidden_toast'));
  }
  /** a reported picture (#253): erased for good, and its message hidden */
  async function deleteImage(r: ReportRow) {
    const m = r.message!;
    if (!(await askConfirm({ title: t('admin.rep.image_delete_title'), body: t('admin.rep.image_delete_body'), confirm: t('admin.rep.image_delete'), danger: true }))) return;
    await moderate(r, `/admin/messages/${m.id}/image`, undefined, t('admin.rep.image_deleted_toast'), 'DELETE');
  }
  async function resolve(r: ReportRow) {
    const action = actionFor[r.id] ?? 'none';
    if (!(await askConfirm({ title: t('admin.rep.resolve_title'), body: t('admin.rep.resolve_body', { action: t(`admin.rep.action.${action}`) }),
      confirm: t('admin.rep.resolve') }))) return;
    await moderate(r, `/admin/reports/${r.id}/resolve`, { action }, t('admin.rep.resolved_toast'));
  }
  async function dismiss(r: ReportRow) {
    if (!(await askConfirm({ title: t('admin.rep.dismiss_title'), body: t('admin.rep.dismiss_body'), confirm: t('admin.rep.dismiss') }))) return;
    await moderate(r, `/admin/reports/${r.id}/dismiss`, undefined, t('admin.rep.dismissed_toast'));
  }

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

  function show(next: Tab, nextFilter: Filter = filter, nextStatus: ReportFilter = reportFilter) {
    // never show the rows of the previous filter under the new one, not even for a moment
    if (nextFilter !== filter) { gameRows = []; more = false; }
    if (nextStatus !== reportFilter) { reports = []; moreReports = false; }
    tab = next;
    filter = nextFilter;
    reportFilter = nextStatus;
    const params = new URLSearchParams({ tab: next, ...(next === 'games' ? { filter: nextFilter } : {}),
      ...(next === 'reports' ? { status: nextStatus } : {}) });
    goto(`?${params}`, { replaceState: true, keepFocus: true, noScroll: true });
  }
  // the open tab stays in sight in its row, also when arriving from a link
  let tabRow = $state<HTMLElement>();
  $effect(() => {
    const el = tabRow?.querySelector<HTMLElement>(`#tab-${tab}`);
    if (tabRow && el) tabRow.scrollLeft = Math.max(0, el.offsetLeft - tabRow.offsetLeft - (tabRow.clientWidth - el.offsetWidth) / 2);
  });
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
  async function autopilotEverywhere() {
    if (!(await askConfirm({ title: t('admin.g.autopilot_all_title'), body: t('admin.g.autopilot_all_body'), confirm: t('admin.g.autopilot_all') }))) return;
    try {
      const r = await api<{ changed: number }>('/admin/games/autopilot-after-timeout', { method: 'POST' });
      toast(t('admin.g.autopilot_all_done', { n: r.changed }), 'good');
      await loadGames(filter);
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

<div class="container stack" style="max-width: {wide && tab === 'users' ? 1140 : 900}px">
  <BackLink />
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
    <div class="tabline" role="tablist" data-slides bind:this={tabRow} aria-label={t('admin.title')}>
      {#each TABS as key (key)}
        <button role="tab" id="tab-{key}" aria-selected={tab === key} onclick={() => show(key)}>{t(`admin.tab.${key}`)}{#if key === 'requests' && overview?.access_requests.pending}{' '}<span class="count alert">{overview.access_requests.pending}</span>{/if}{#if key === 'reports' && openReports}{' '}<span class="count alert">{openReports}</span>{/if}</button>
      {/each}
    </div>

    {#if tab === 'summary' && overview}
      <section class="card stack" aria-label={t('admin.tab.summary')}>
        <p>{t('admin.s_users', overview.users)}</p>
        <p>{t('admin.s_games', overview.games)}</p>
        {#if overview.access_requests.pending}
          <p><button class="secondary go" onclick={() => show('requests')}>{t('admin.s_requests', { n: overview.access_requests.pending })}<Icon name="next" /></button></p>
        {/if}
        {#if overview.reports?.open}
          <p><button class="secondary go" onclick={() => show('reports', filter, 'open')}>{t('admin.s_reports', { n: overview.reports.open })}<Icon name="next" /></button></p>
        {/if}
        <p class:warn={overview.worker.overdue_turns || overview.worker.stuck_notifications}>
          {#if overview.worker.overdue_turns || overview.worker.stuck_notifications}<Icon name="alert" />{/if}
          {overview.worker.overdue_turns || overview.worker.stuck_notifications ? t('admin.s_worker_bad', overview.worker) : t('admin.s_worker_ok')}
          {#if overview.worker.last_notification_sent_at}{t('admin.s_last_notice', { when: formatDateTime(overview.worker.last_notification_sent_at) })}{/if}
        </p>
        {#if overview.worker.overdue_turns}
          <p><button class="secondary go" onclick={() => show('games', 'stuck')}>{t('admin.g.see_stuck')}<Icon name="next" /></button></p>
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
                  <span><strong>{r.display_name}</strong> <span class="badge">{t(`admin.req.status_${r.status}`)}</span>{#if r.registered}{' '}<span class="badge">{t('admin.req.registered')}</span>{/if}</span>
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
    {:else if tab === 'reports'}
      <section class="card stack" aria-labelledby="rep-title">
        <h2 id="rep-title" class="sub">{t('admin.tab.reports')}</h2>
        <p class="muted small">{t('admin.rep.help')}</p>
        <div class="seg filters rep-filters" role="group" aria-label={t('admin.rep.filters')}>
          {#each REPORT_FILTERS as f (f)}
            <button aria-pressed={reportFilter === f} class="choice" class:on={reportFilter === f} onclick={() => show('reports', filter, f)}>
              {t(`admin.rep.filter.${f}`)}{#if reportCounts}{' '}<span class="count" class:alert={f === 'open' && reportCounts.open > 0}>{reportCount(f)}</span>{/if}
            </button>
          {/each}
        </div>
        {#if reportCounts && reports.length === 0 && reportCount(reportFilter) === 0}
          <p class="muted">{t(reportFilter === 'open' ? 'admin.rep.empty_open' : 'admin.rep.empty')}</p>
        {/if}
        <ul class="reports">
          {#each reports as r (r.id)}
            <li class="report">
              <div class="rep-head">
                <h3 id="rep-{r.id}">{t(`report.reason.${r.reason}`)}</h3>
                <span class="badge">{t(`admin.rep.kind.${r.kind}`)}</span>
                {#if r.status !== 'open' || reportFilter === 'all'}<span class="badge" class:done={r.status !== 'open'}>{t(`admin.rep.status.${r.status}`)}</span>{/if}
                <time class="muted small" datetime={r.created_at}>{formatDateTime(r.created_at)}</time>
              </div>
              {#if r.message}
                <figure class="msg">
                  {#if r.message.text || !r.message.image}<blockquote>{r.message.text || t('admin.rep.no_text')}</blockquote>{/if}
                  {#if r.message.image}
                    <ChatImage src={`/admin/messages/${r.message.id}/image`} name={r.message.author ?? '—'} width={r.message.image.width} height={r.message.image.height} expired={r.message.image.expired} />
                  {/if}
                  <figcaption class="small muted">
                    {#if r.message.game_name}{t('admin.rep.in_game', { game: r.message.game_name, author: r.message.author ?? '—' })}{/if}
                    {#if r.message.hidden}{' '}<span class="badge bad">{t('admin.rep.msg_hidden')}</span>{/if}
                    {#if r.message.deleted}{' '}<span class="badge">{t('admin.rep.msg_deleted')}</span>{/if}
                    {#if !r.message.exists}{' '}<span class="badge">{t('admin.rep.msg_gone')}</span>{/if}
                  </figcaption>
                </figure>
              {/if}
              <dl class="facts">
                <dt>{t('admin.rep.reporter')}</dt>
                <dd>{personName(r.reporter)}</dd>
                <dt>{t('admin.rep.reported')}</dt>
                <dd>
                  {personName(r.reported)}{#if r.reported?.disabled}{' '}<span class="badge">{t('admin.disabled')}</span>{/if}
                  {#if r.other_reports_about_them}<span class="muted small block">{t('admin.rep.others', { n: r.other_reports_about_them })}</span>{/if}
                </dd>
                {#if r.details}
                  <dt>{t('admin.rep.details')}</dt>
                  <dd class="details">{r.details}</dd>
                {/if}
                {#if r.status !== 'open'}
                  <dt>{t('admin.rep.outcome')}</dt>
                  <dd>
                    {r.action ? t(`admin.rep.action.${r.action}`) : t('admin.rep.status.dismissed')}
                    <span class="muted small block">{r.resolved_by ? t('admin.rep.closed_by', { who: r.resolved_by, when: formatDateTime(r.resolved_at) }) : formatDateTime(r.resolved_at)}</span>
                  </dd>
                {/if}
              </dl>
              <div class="rep-actions">
                {#if r.message?.game_id}
                  <a class="btn small secondary" href="{base}/games/{r.message.game_id}?admin" aria-label={t('admin.g.watch_label', { name: r.message.game_name ?? '' })}>{t('admin.g.watch')}</a>
                {/if}
                {#if r.message && r.message.exists && (r.message.hidden || !r.message.deleted)}
                  <button class="small secondary" disabled={working === r.id} onclick={() => toggleHidden(r)}>{r.message.hidden ? t('admin.rep.unhide') : t('admin.rep.hide')}</button>
                {/if}
                {#if r.message?.image && !r.message.image.expired}
                  <button class="small quiet danger" disabled={working === r.id} onclick={() => deleteImage(r)}><Icon name="alert" />{t('admin.rep.image_delete')}</button>
                {/if}
                {#if r.status === 'open'}
                  <span class="resolve">
                    <label for="rep-action-{r.id}" class="small">{t('admin.rep.action_label')}</label>
                    <select id="rep-action-{r.id}" value={actionFor[r.id] ?? 'none'} onchange={(e) => (actionFor[r.id] = e.currentTarget.value)}>
                      {#each RESOLVE_ACTIONS as a (a)}<option value={a}>{t(`admin.rep.action.${a}`)}</option>{/each}
                    </select>
                    <button class="small" disabled={working === r.id} onclick={() => resolve(r)}>{t('admin.rep.resolve')}</button>
                  </span>
                  <button class="small secondary" disabled={working === r.id} onclick={() => dismiss(r)}>{t('admin.rep.dismiss')}</button>
                {/if}
              </div>
            </li>
          {/each}
        </ul>
        {#if moreReports}<button class="secondary" onclick={() => loadReports(reportFilter, true)}>{t('admin.rep.more')}</button>{/if}
      </section>
    {:else if tab === 'games'}
      <section class="card stack" aria-label={t('admin.tab.games')}>
        <div class="seg filters" role="group" aria-label={t('admin.g.filters')}>
          {#each FILTERS as f (f)}
            <button aria-pressed={filter === f} class="choice" class:on={filter === f} onclick={() => show('games', f)}>
              {t(`admin.g.filter.${f}`)}{#if counts}{' '}<span class="count" class:alert={f === 'stuck' && counts.stuck > 0}>{counts[f]}</span>{/if}
            </button>
          {/each}
        </div>
        {#if filter === 'active' && gameRows.some((g) => !g.autopilot_after_timeout)}
          <p><button class="small secondary" onclick={autopilotEverywhere}>{t('admin.g.autopilot_all')}</button></p>
        {/if}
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
                  {g.players.map((p) => (p.bot ? `${p.name} (${t('bot.badge')})` : p.name)).join(' · ')}{#if g.round && g.status === 'active'}{' · '}{t('admin.g.round', { n: g.round })}{/if}
                </span>
                {#if gameLine(g)}<span class="small" class:warn={g.stuck === 'overdue'}>{gameLine(g)}</span>{/if}
                {#if g.status === 'active' && !g.autopilot_after_timeout}<span class="small">{t('admin.g.autopilot_missing')}</span>{/if}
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
        {#snippet userActions(u: UserRow)}
          {#if u.id !== session.me?.id && (!u.is_admin || u.two_factor)}
            <div class="row user-actions">
              {#if u.two_factor}<button class="small secondary" onclick={() => resetTwoFactor(u)}>{t('admin.tfa_reset')}</button>{/if}
              {#if !u.is_admin}<button class="small secondary" onclick={() => toggle(u)}>{u.disabled ? t('admin.enable') : t('admin.disable')}</button>{/if}
            </div>
          {/if}
        {/snippet}
        {#if wide}
          <!-- on a wide screen, one line per account in columns (on a phone, the list below) -->
          <div class="table-wrap">
            <table class="users">
              <thead>
                <tr>
                  <th scope="col">{t('admin.col.name')}</th><th scope="col">{t('admin.col.email')}</th>
                  <th scope="col" class="num">{t('admin.col.games')}</th><th scope="col">{t('admin.col.seen')}</th>
                  <th scope="col">{t('admin.col.state')}</th><th scope="col">{t('admin.col.actions')}</th>
                </tr>
              </thead>
              <tbody>
                {#each users as u (u.id)}
                  <tr data-user-row>
                    <th scope="row"><strong>{u.display_name}</strong>{#if u.is_admin}{' '}<span class="badge">{t('admin.admin')}</span>{/if}{#if u.two_factor}{' '}<span class="badge">{t('admin.tfa_badge')}</span>{/if}</th>
                    <td class="mail">{u.email.split('@')[0]}<wbr />@{u.email.split('@').slice(1).join('@')}{#if !u.verified}<br /><span class="muted small">{t('admin.unverified')}</span>{/if}</td>
                    <td class="num">{u.games}</td>
                    <td>{u.last_seen_at ? formatDateTime(u.last_seen_at) : t('admin.never')}</td>
                    <td>{#if u.disabled}<span class="badge">{t('admin.disabled')}</span>{:else}{t('admin.active')}{/if}</td>
                    <td>{@render userActions(u)}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        {:else}
        <ul class="rows">
          {#each users as u (u.id)}
            <li data-user-row>
              <div class="who">
                <span><strong>{u.display_name}</strong>{#if u.is_admin}{' '}<span class="badge">{t('admin.admin')}</span>{/if}{#if u.disabled}{' '}<span class="badge">{t('admin.disabled')}</span>{/if}{#if u.two_factor}{' '}<span class="badge">{t('admin.tfa_badge')}</span>{/if}</span>
                <span class="muted small">{u.email} · {t('admin.user_meta', { games: u.games, when: u.last_seen_at ? formatDateTime(u.last_seen_at) : t('admin.never') })}{u.verified ? '' : ` · ${t('admin.unverified')}`}</span>
              </div>
              {@render userActions(u)}
            </li>
          {/each}
        </ul>
        {/if}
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
  /* the summary's ways into each tab: buttons with an arrow, the text first */
  .go { text-align: left; }
  .seg { display: flex; gap: 10px 8px; flex-wrap: wrap; }
  /* the look is in app.css (.choice); here only the size */
  .seg button { min-height: 44px; padding: 6px 14px; }
  .rows { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
  .rows li { display: flex; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px solid var(--line); }
  .who { flex: 1; min-width: 0; display: grid; gap: 2px; overflow-wrap: anywhere; }
  .user-actions { gap: 6px; justify-content: flex-end; }
  /* on a phone the buttons of an account go under its details, never over them */
  @media (max-width: 600px) { .rows li[data-user-row] { flex-wrap: wrap; } .rows li[data-user-row] .who { flex-basis: 100%; } }
  .table-wrap { overflow-x: auto; }
  .users { width: 100%; border-collapse: collapse; }
  .users th, .users td { text-align: left; vertical-align: middle; padding: 8px 10px; border-bottom: 1px solid var(--line); }
  .users thead th { background: var(--surface-2); font-size: 0.88rem; }
  .users tbody th { font-weight: 400; }
  /* a long address breaks after its name, at the @, and only splits further if it still does not fit */
  .users .mail { overflow-wrap: break-word; min-width: 22ch; }
  .users tbody th { max-width: 18ch; overflow-wrap: break-word; }
  .users .num { text-align: right; font-variant-numeric: tabular-nums; }
  .users .user-actions { margin: 0; flex-wrap: nowrap; }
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
  /* reports (#130): one card each, the reported message as a quote */
  .reports { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
  .report { display: grid; gap: 8px; padding: 12px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-2); min-width: 0; }
  .rep-head { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; }
  .rep-head h3 { margin: 0; font-size: 1rem; }
  .rep-head time { margin-left: auto; }
  .badge.done { border-style: dashed; }
  .msg { margin: 0; display: grid; gap: 4px; }
  .msg blockquote {
    margin: 0; padding: 8px 12px; border-left: 4px solid var(--text); background: var(--surface); border-radius: var(--radius-sm);
    white-space: pre-wrap; overflow-wrap: anywhere;
  }
  .facts { margin: 0; display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 4px 12px; }
  .facts dt { font-weight: 700; font-size: 0.85rem; }
  .facts dd { margin: 0; overflow-wrap: anywhere; }
  .facts .details { white-space: pre-wrap; }
  .block { display: block; }
  .rep-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .resolve { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .resolve select { width: auto; min-height: 34px; padding: 4px 8px; }
  @media (max-width: 480px) {
    .facts { grid-template-columns: minmax(0, 1fr); }
    .facts dd { margin-bottom: 4px; }
  }
  h2.sub { margin: 0; font-size: 1.1rem; }
</style>
