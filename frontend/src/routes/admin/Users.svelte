<script lang="ts">
  /* The accounts: a table on a wide screen; on a phone or a tablet, short rows that open a sheet
     with the rest and the actions. */
  import CheckRow from '$lib/components/CheckRow.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import Sheet from '$lib/components/Sheet.svelte';
  import { api, ApiError } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import { errorMessage, formatDateTime, t } from '$lib/i18n/index.svelte';
  import { session } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';
  import { untrack } from 'svelte';
  import Filters from './Filters.svelte';
  import { USER_FILTERS, type UserFilter, type UserRow, type UsersPage } from './types';

  /** `look`: who to look for on arriving (from a report) */
  let { wide, onchange, look = '' }: { wide: boolean; onchange: () => void; look?: string } = $props();
  const PAGE = 50;
  let users = $state<UserRow[] | null>(null);
  let counts = $state<UsersPage['counts'] | null>(null);
  let more = $state(false);
  let filter = $state<UserFilter>('all');
  let q = $state(untrack(() => look));
  let busy = $state(false);
  let error = $state<string | null>(null);
  let openId = $state<number | null>(null);
  const open = $derived(users?.find((u) => u.id === openId) ?? null);
  const close = () => (openId = null);

  /** a page more, or the list again with as many as there were. Only the last question asked is answered:
   *  a slower one from before would put back people nobody is looking for */
  let asked = 0;
  async function load({ append = false, keep = false } = {}) {
    const turn = ++asked;
    const size = keep ? Math.min(500, Math.max(PAGE, users?.length ?? 0)) : PAGE;
    busy = true;
    try {
      const r = await api<UsersPage>(`/admin/accounts?${new URLSearchParams({ q, filter, limit: String(size), offset: String(append ? users?.length ?? 0 : 0) })}`);
      if (turn !== asked) return;
      const known = new Set(append ? users?.map((u) => u.id) : []);
      users = append ? [...(users ?? []), ...r.users.filter((u) => !known.has(u.id))] : r.users;
      ({ counts, more } = r);
      error = null;
    } catch (e) {
      if (turn === asked) error = errorMessage(e instanceof ApiError ? e.code : undefined);
    } finally {
      if (turn === asked) busy = false;
    }
  }
  load();
  function pick(f: UserFilter) {
    filter = f;
    users = null;
    load();
  }

  async function act(path: string, done?: string, how: { method: string; body?: unknown } = { method: 'POST' }) {
    try {
      await api(path, how);
      onchange();
    } catch (e) {
      error = errorMessage(e instanceof ApiError ? e.code : undefined);
      return;
    }
    if (done) toast(done, 'good');
    await load({ keep: true });
  }
  async function confirmEmail(u: UserRow) {
    if (!(await askConfirm({ title: t('admin.u.confirm_title', { name: u.display_name }), body: t('admin.u.confirm_body', { email: u.email }), confirm: t('admin.u.confirm') }))) return;
    await act(`/admin/users/${u.id}/confirm-email`, t('admin.u.confirmed'));
  }
  async function toggle(u: UserRow) {
    if (!u.disabled && !(await askConfirm({ title: t('admin.disable_title', { name: u.display_name }), body: t('admin.disable_body'), confirm: t('admin.disable') }))) return;
    await act(`/admin/users/${u.id}/${u.disabled ? 'enable' : 'disable'}`);
  }
  async function resetTwoFactor(u: UserRow) {
    if (!(await askConfirm({ title: t('admin.tfa_reset_title', { name: u.display_name }), body: t('admin.tfa_reset_body'),
      confirm: t('admin.tfa_reset'), danger: true }))) return;
    await act(`/admin/users/${u.id}/two-factor-reset`);
  }
  const mark = (u: UserRow, on: boolean) =>
    act(`/admin/users/${u.id}/house`, t(on ? 'admin.u.house_on' : 'admin.u.house_off', { name: u.display_name }), { method: 'PUT', body: { on } });
  const seen = (u: UserRow) => (u.last_seen_at ? formatDateTime(u.last_seen_at) : t('admin.never'));
</script>

{#snippet actions(u: UserRow, small: boolean)}
  {#if u.id !== session.me?.id && (!u.is_admin || u.two_factor || !u.verified)}
    <div class="actions" class:line={small}>
      <!-- (the table has it next to the address) -->
      {#if !u.verified && !small}<button class="secondary" onclick={() => confirmEmail(u)}>{t('admin.u.confirm')}</button>{/if}
      {#if u.two_factor}<button class="secondary" class:small onclick={() => resetTwoFactor(u)}>{t('admin.tfa_reset')}</button>{/if}
      {#if !u.is_admin}<button class={u.disabled || small ? 'secondary' : 'quiet danger'} class:small onclick={() => toggle(u)}>{#if !u.disabled && !small}<Icon name="alert" />{/if}{u.disabled ? t('admin.enable') : t('admin.disable')}</button>{/if}
    </div>
  {/if}
{/snippet}

<section class="card stack" aria-label={t('admin.tab.users')}>
  {#if error && !open}<p class="error" role="alert">{error}</p>{/if}
  <form class="find" onsubmit={(e) => { e.preventDefault(); load(); }}>
    <label>{t('admin.search')}<input type="search" bind:value={q} /></label>
    <button type="submit" class="secondary" disabled={busy}>{t('admin.search_btn')}</button>
  </form>
  <div class="pick"><Filters label={t('admin.u.filters')} value={filter} onpick={pick}
    items={USER_FILTERS.map((f) => ({ key: f, text: t(`admin.u.filter.${f}`), count: counts?.[f] }))} /></div>
  {#if !users}
    {#if !error}<p class="muted">{t('common.loading')}</p>{/if}
  {:else if users.length === 0}
    <p class="muted">{t('admin.no_users')}</p>
  {:else if wide}
    <div class="table-wrap">
      <table>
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
              <th scope="row"><strong>{u.display_name}</strong>{#if u.username}{' '}<span class="muted small nick">@{u.username}</span>{/if}{#if u.is_admin}{' '}<span class="badge">{t('admin.admin')}</span>{/if}{#if u.two_factor}{' '}<span class="badge">{t('admin.tfa_badge')}</span>{/if}{#if u.house}{' '}<span class="badge">{t('profile.house')}</span>{/if}</th>
              <td class="mail">{u.email.split('@')[0]}<wbr />@{u.email.split('@').slice(1).join('@')}{#if !u.verified}<span class="unsure"><span class="muted small">{t('admin.unverified')}</span><button class="secondary small" onclick={() => confirmEmail(u)}>{t('admin.u.confirm')}</button></span>{/if}</td>
              <td class="num">{u.games}</td>
              <td>{seen(u)}</td>
              <td>{#if u.disabled}<span class="badge">{t('admin.disabled')}</span>{:else}{t('admin.active')}{/if}</td>
              <td>{@render actions(u, true)}<div class="actions line house"><button class="secondary small" aria-label={t(u.house ? 'admin.u.house_take_from' : 'admin.u.house_give_to', { name: u.display_name })} onclick={() => mark(u, !u.house)}>{t(u.house ? 'admin.u.house_take' : 'admin.u.house_give')}</button></div></td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
  {:else}
    <ul class="list">
      {#each users as u (u.id)}
        <li data-user-row>
          <button class="plain r" onclick={() => { error = null; openId = u.id; }}>
            <span class="t">
              <span><strong>{u.display_name}</strong>{#if u.username}{' '}<span class="muted nick">@{u.username}</span>{/if}{#if u.is_admin}{' '}<span class="badge">{t('admin.admin')}</span>{/if}{#if u.house}{' '}<span class="badge">{t('profile.house')}</span>{/if}{#if u.disabled}{' '}<span class="badge bad">{t('admin.disabled')}</span>{/if}{#if !u.verified}{' '}<span class="badge">{t('admin.unverified')}</span>{/if}</span>
              <span class="muted">{t('admin.user_line', { games: u.games, when: u.last_seen_at ? formatDateTime(u.last_seen_at) : null })}</span>
            </span>
            <Icon name="next" />
          </button>
        </li>
      {/each}
    </ul>
  {/if}
  {#if users?.length && counts}
    <p class="muted small" role="status">{t('admin.u.showing', { n: users.length, total: counts[filter] })}</p>
    {#if more}<div><button class="secondary" disabled={busy} onclick={() => load({ append: true })}>{t('admin.g.more')}</button></div>{/if}
  {/if}
</section>

{#if open && !wide}
  <Sheet label={open.display_name} onclose={close}>
    <div class="head">
      <h2>{open.display_name}{#if open.username}{' '}<span class="muted small nick">@{open.username}</span>{/if}{#if open.is_admin}{' '}<span class="badge">{t('admin.admin')}</span>{/if}{#if open.two_factor}{' '}<span class="badge">{t('admin.tfa_badge')}</span>{/if}</h2>
      <button type="button" class="plain x" aria-label={t('common.close')} onclick={close}><Icon name="close" size="1.3em" /></button>
    </div>
    {#if error}<p class="error" role="alert">{error}</p>{/if}
    <dl>
      <dt>{t('admin.col.email')}</dt><dd>{open.email}{#if !open.verified}<span class="muted small">{t('admin.unverified')}</span>{/if}</dd>
      <dt>{t('admin.col.games')}</dt><dd>{open.games}</dd>
      <dt>{t('admin.col.seen')}</dt><dd>{seen(open)}</dd>
      <dt>{t('admin.col.state')}</dt><dd>{open.disabled ? t('admin.disabled') : t('admin.active')}</dd>
    </dl>
    <CheckRow label={t('admin.u.house', { name: open.display_name })} help={t('admin.u.house_help')} checked={open.house} onchange={(on) => open && mark(open, on)} />
    {@render actions(open, false)}
  </Sheet>
{/if}

<style>
  .find { display: flex; align-items: flex-end; gap: 8px; }
  .find label { flex: 1; min-width: 0; }
  .pick { min-width: 0; padding-top: 8px; }
  .unsure { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; margin-top: 4px; }
  .nick { font-weight: 400; font-family: var(--font-body, inherit); }
  .list { list-style: none; margin: 0; padding: 0; }
  .list li + li { border-top: 1px solid var(--line); }
  .r { display: flex; align-items: center; gap: 12px; width: 100%; min-height: 60px; padding: 8px 0; text-align: left; color: var(--text); font-weight: 400; }
  .t { flex: 1; min-width: 0; display: grid; gap: 2px; overflow-wrap: anywhere; }
  .t .muted { font-size: 0.92rem; }
  .badge.bad { color: var(--bad); border-color: var(--bad); }
  .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .head h2 { margin: 0; overflow-wrap: anywhere; min-width: 0; }
  .x { flex: none; width: 44px; height: 44px; margin: -8px -8px -8px 0; }
  dl { margin: 0; display: grid; grid-template-columns: max-content minmax(0, 1fr); gap: 7px 16px; }
  dt { color: var(--muted); }
  dd { margin: 0; font-weight: 700; overflow-wrap: anywhere; }
  dd .small { display: block; font-weight: 400; }
  .actions { display: grid; gap: 8px; border-top: 1px solid var(--line); padding-top: 14px; }
  .actions.line { display: flex; flex-wrap: wrap; justify-content: flex-end; border: 0; padding: 0; gap: 6px; }
  .house:not(:first-child) { margin-top: 6px; }
  .table-wrap { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; }
  th, td { text-align: left; vertical-align: middle; padding: 8px 10px; border-bottom: 1px solid var(--line); }
  thead th { background: var(--surface-2); font-size: 0.88rem; }
  tbody th { font-weight: 400; max-width: 18ch; overflow-wrap: break-word; }
  /* a long address breaks after its name, at the @, and only splits further if it still does not fit */
  .mail { overflow-wrap: break-word; min-width: 22ch; }
  .num { text-align: right; font-variant-numeric: tabular-nums; }
</style>
