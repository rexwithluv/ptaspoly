<script lang="ts">
  import { untrack } from 'svelte';
  import BackLink from '$lib/components/BackLink.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import { APP_NAME } from '$lib/brand';
  import ChatImage from '$lib/components/ChatImage.svelte';
  import CopyLink from '$lib/components/CopyLink.svelte';
  import Feedback from './Feedback.svelte';
  import Filters from './Filters.svelte';
  import Games from './Games.svelte';
  import Soundtracks from './Soundtracks.svelte';
  import Summary from './Summary.svelte';
  import Users from './Users.svelte';
  import { FEEDBACK_FILTERS, FILTERS, type FeedbackFilter, type Filter, type Overview } from './types';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import { errorMessage, formatDateTime, t } from '$lib/i18n/index.svelte';
  import CheckRow from '$lib/components/CheckRow.svelte';
  import { session } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';

  /* Admin panel (issue #33): summary, games (#116), reports (#130), accounts and invitations. Only for is_admin accounts. */
  type AccessRow = { id: number; email: string; display_name: string; locale: 'es' | 'gl'; status: 'pending' | 'approved' | 'declined';
    created_at: string; confirmed_at: string | null; decided_at: string | null; registered: boolean; mail_pending: boolean };
  type Invite = { code: string; link: string; uses: number; max_uses: number; expires_at: string; created_by: string | null; created_at: string };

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

  const TABS = ['summary', 'requests', 'reports', 'feedback', 'games', 'users', 'invites', 'soundtrack'] as const;
  type Tab = (typeof TABS)[number];
  // the tab and the games filter live in the address, so «back» from a game lands in the same place
  const fromUrl = (key: string, list: readonly string[], fallback: string) => {
    const v = page.url.searchParams.get(key);
    return v && list.includes(v) ? v : fallback;
  };
  let tab = $state<Tab>(fromUrl('tab', TABS, 'summary') as Tab);
  let filter = $state<Filter>(fromUrl('filter', FILTERS, 'active') as Filter);
  let overview = $state<Overview | null>(null);
  // tables on a wide screen, short rows on a phone (#100)
  let wide = $state(false);
  $effect(() => {
    const mq = matchMedia('(min-width: 1000px)');
    const set = () => (wide = mq.matches);
    set();
    mq.addEventListener('change', set);
    return () => mq.removeEventListener('change', set);
  });
  let invites = $state<Invite[]>([]);
  let error = $state<string | null>(null);
  let newInvite = $state({ max_uses: 5, expires_days: 7 });
  let requests = $state<{ pending: AccessRow[]; decided: AccessRow[] } | null>(null);
  let deciding = $state<number | null>(null);
  let reportFilter = $state<ReportFilter>(fromUrl('status', REPORT_FILTERS, 'open') as ReportFilter);
  let feedbackFilter = $state<FeedbackFilter>(fromUrl('box', FEEDBACK_FILTERS, 'open') as FeedbackFilter);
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
      [overview, invites] = await Promise.all([
        api<Overview>('/admin/overview'), api<Invite[]>('/admin/invitations')
      ]);
    } catch {
      error = t('err.generic');
    }
  }
  // two-step verification is mandatory for the administration (#129): nothing loads without it
  const canAdmin = $derived(!!session.me?.is_admin && !session.me.two_factor_required);
  $effect(() => { if (canAdmin) load(); });
  // what is dealt with here goes from the number in the menu at once
  $effect(() => {
    const n = overview && overview.access_requests.pending + (overview.reports?.open ?? 0) + (overview.feedback?.open ?? 0);
    if (n !== null) untrack(() => { if (session.me) session.me.admin_waiting = n; });
  });
  $effect(() => { if (canAdmin && tab === 'requests') { loadRequests(); loadDoor(); } });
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

  /* who can create an account (v3): anybody, or only with an invitation or from the waiting list */
  let registration = $state<{ open: boolean; today: number; per_day: number } | null>(null);
  async function loadDoor() {
    try { registration = await api('/admin/registration'); } catch (err) { error = errorMessage(err instanceof ApiError ? err.code : undefined); }
  }
  async function setDoor(open: boolean) {
    if (registration) registration.open = open;
    try { registration = await api('/admin/registration', { method: 'PUT', body: { open } }); } catch (err) { await loadDoor(); error = errorMessage(err instanceof ApiError ? err.code : undefined); }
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

  function show(next: Tab, nextFilter: Filter = filter, nextStatus: ReportFilter = reportFilter, nextBox: FeedbackFilter = feedbackFilter) {
    if (next !== 'users') look = '';
    // never show the rows of the previous filter under the new one, not even for a moment
    if (nextStatus !== reportFilter) { reports = []; moreReports = false; }
    tab = next;
    filter = nextFilter;
    reportFilter = nextStatus;
    feedbackFilter = nextBox;
    const params = new URLSearchParams({ tab: next, ...(next === 'games' ? { filter: nextFilter } : {}),
      ...(next === 'reports' ? { status: nextStatus } : {}), ...(next === 'feedback' ? { box: nextBox } : {}) });
    goto(`?${params}`, { replaceState: true, keepFocus: true, noScroll: true });
  }
  // the open tab stays in sight in its row, also when arriving from a link and once the counts
  // of the others, which come later, have pushed it aside
  let tabRow = $state<HTMLElement>();
  $effect(() => {
    void overview;
    const el = tabRow?.querySelector<HTMLElement>(`#tab-${tab}`);
    if (tabRow && el) tabRow.scrollLeft = Math.max(0, el.offsetLeft - tabRow.offsetLeft - (tabRow.clientWidth - el.offsetWidth) / 2);
  });
  let inviting = $state(false);
  async function changeInvites(action: () => Promise<unknown>, done: string) {
    inviting = true;
    try {
      await action();
      toast(done, 'good');
      invites = await api<Invite[]>('/admin/invitations');
    } catch (err) {
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
    } finally {
      inviting = false;
    }
  }
  function createInvite(e: Event) {
    e.preventDefault();
    return changeInvites(() => api('/invitations', { method: 'POST', body: newInvite }), t('admin.inv.created'));
  }
  async function cancelInvite(i: Invite) {
    if (!(await askConfirm({ title: t('admin.inv.cancel_title'), body: t('admin.inv.cancel_body'), confirm: t('admin.inv.cancel'), danger: true }))) return;
    await changeInvites(() => api(`/admin/invitations/${i.code}`, { method: 'DELETE' }), t('admin.inv.cancelled'));
  }
  const inviteState = (i: Invite) => (i.uses >= i.max_uses ? 'used' : new Date(i.expires_at + 'Z') <= new Date() ? 'over' : 'on');

  /** from a report to the account it is about */
  let look = $state('');
  function seeAccount(p: { name: string; username: string | null }) {
    look = p.username ? `@${p.username}` : p.name;
    show('users');
  }
</script>

<svelte:head><title>{t('admin.title')} · {APP_NAME}</title></svelte:head>

<div class="container stack" style="max-width: {['summary', 'games', 'users'].includes(tab) ? 1140 : 900}px">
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
        <button role="tab" id="tab-{key}" aria-selected={tab === key} onclick={() => show(key)}>{t(`admin.tab.${key}`)}{#if key === 'requests' && overview?.access_requests.pending}{' '}<span class="count alert">{overview.access_requests.pending}</span>{/if}{#if key === 'reports' && openReports}{' '}<span class="count alert">{openReports}</span>{/if}{#if key === 'feedback' && overview?.feedback?.open}{' '}<span class="count alert">{overview.feedback.open}</span>{/if}</button>
      {/each}
    </div>

    {#if tab === 'summary' && overview}
      <Summary {overview} onrequests={() => show('requests')} onreports={() => show('reports', filter, 'open')} onfeedback={() => show('feedback', filter, reportFilter, 'open')} onstuck={() => show('games', 'stuck')} />
    {:else if tab === 'requests'}
      <section class="card stack" aria-labelledby="door-title">
        <h2 id="door-title" class="sub">{t('admin.door.title')}</h2>
        {#if registration}
          <CheckRow label={t('admin.door.open')} help={t('admin.door.help')} checked={registration.open} onchange={setDoor} />
          <p class="muted small">{t('admin.door.today', { n: registration.today, max: registration.per_day })}</p>
        {:else}<p class="muted loading">{t('common.loading')}</p>{/if}
      </section>
      <section class="card stack" aria-labelledby="req-title">
        <h2 id="req-title" class="sub">{t('admin.req.title')}</h2>
        <p class="muted small">{t('admin.req.help')}</p>
        {#if !requests}
          <p class="muted loading">{t('common.loading')}</p>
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
        <Filters label={t('admin.rep.filters')} value={reportFilter} onpick={(f) => show('reports', filter, f)}
          items={REPORT_FILTERS.map((f) => ({ key: f, text: t(`admin.rep.filter.${f}`), count: reportCounts ? reportCount(f) : undefined, alert: f === 'open' && !!reportCounts?.open }))} />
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
                {#if r.reported}<button class="small secondary" onclick={() => seeAccount(r.reported!)}>{t('admin.rep.see_account')}</button>{/if}
                {#if r.message?.game_id}
                  <a class="btn small secondary" href="{base}/games/{r.message.game_id}?admin=reports" aria-label={t('admin.g.watch_label', { name: r.message.game_name ?? '' })}>{t('admin.g.watch')}</a>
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
    {:else if tab === 'feedback'}
      <Feedback filter={feedbackFilter} reach={overview?.notices_to_you} onfilter={(f) => show('feedback', filter, reportFilter, f)} onaccount={seeAccount} oncount={(open) => { if (overview) overview.feedback = { open }; }} />
    {:else if tab === 'games'}
      <Games {filter} {wide} onfilter={(f) => show('games', f)} />
    {:else if tab === 'users'}
      <Users {wide} {look} onchange={load} />
    {:else if tab === 'soundtrack'}
      <Soundtracks />
    {:else if tab === 'invites'}
      <section class="card stack" aria-label={t('admin.tab.invites')}>
        <form class="row" onsubmit={createInvite}>
          <label>{t('admin.uses')}<input type="number" min="1" max="50" bind:value={newInvite.max_uses} /></label>
          <label>{t('admin.days')}<input type="number" min="1" max="30" bind:value={newInvite.expires_days} /></label>
          <button type="submit" disabled={inviting}>{t('lobby.create_invite')}</button>
        </form>
        {#if !invites.length}<p class="muted">{t('admin.inv.none')}</p>{/if}
        <ul class="rows">
          {#each invites as i (i.code)}
            <li>
              <div class="who">
                {#if inviteState(i) === 'on'}
                  <CopyLink value={i.link} label={t('admin.link')} hideLabel />
                  <span class="muted small">{t('admin.invite_meta', { uses: i.uses, max: i.max_uses, who: i.created_by ?? '—', when: formatDateTime(i.expires_at) })}</span>
                {:else}
                  <span class="muted small">{t(`admin.inv.${inviteState(i)}`, { uses: i.uses, max: i.max_uses, who: i.created_by ?? '—' })}</span>
                {/if}
              </div>
              {#if inviteState(i) === 'on'}<button class="small quiet danger" disabled={inviting} onclick={() => cancelInvite(i)}><Icon name="alert" />{t('admin.inv.cancel')}</button>{/if}
            </li>
          {/each}
        </ul>
      </section>
    {/if}
  {/if}
</div>

<style>
  .rows { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
  .rows li { display: flex; align-items: center; gap: 10px; padding: 8px 0; border-bottom: 1px solid var(--line); }
  .who { flex: 1; min-width: 0; display: grid; gap: 2px; overflow-wrap: anywhere; }
  .user-actions { gap: 6px; justify-content: flex-end; }
  /* on a phone the buttons go below, or a long address is left with a column of three letters */
  @media (max-width: 560px) { .rows li:has(> .user-actions) { display: grid; } .rows li > .user-actions { justify-content: flex-start; } }
  .tfa-needed h2 { margin: 0; display: flex; align-items: center; gap: 8px; }
  .tfa-needed .btn { justify-self: start; }
  .count { font-variant-numeric: tabular-nums; opacity: .8; }
  .count.alert { color: var(--bad); font-weight: 700; opacity: 1; }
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
