<script lang="ts">
  /* Every game, whoever plays it (#116): a table on a wide screen, short rows on a phone. */
  import { base } from '$app/paths';
  import Icon from '$lib/components/Icon.svelte';
  import { api } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import { formatDateTime, t } from '$lib/i18n/index.svelte';
  import { toast } from '$lib/toast.svelte';
  import Filters from './Filters.svelte';
  import GameBrief from './GameBrief.svelte';
  import { FILTERS, type Filter, type GameRow, type GamesPage } from './types';

  let { filter, wide, onfilter }: { filter: Filter; wide: boolean; onfilter: (f: Filter) => void } = $props();
  let rows = $state<GameRow[]>([]);
  let counts = $state<Record<Filter, number> | null>(null);
  let more = $state(false);
  let error = $state<string | null>(null);
  let open = $state<string | null>(null); // the game whose summary is unfolded: one at a time
  // the ones that need a hand go first, among those loaded
  const sorted = $derived([...rows].sort((a, b) => Number(!!b.stuck) - Number(!!a.stuck)));
  const running = $derived(filter === 'active' || filter === 'stuck');

  async function load(which: Filter, append = false) {
    try {
      const r = await api<GamesPage>(`/admin/games?filter=${which}&offset=${append ? rows.length : 0}`);
      if (which !== filter) return;  // another filter was chosen meanwhile
      counts = r.counts;
      rows = append ? [...rows, ...r.games] : r.games;
      more = r.more;
      error = null;
    } catch {
      error = t('err.generic');
    }
  }
  $effect(() => { load(filter); });
  function pick(f: Filter) {
    // never show the rows of the previous filter under the new one, not even for a moment
    if (f !== filter) { rows = []; more = false; open = null; }
    onfilter(f);
  }
  async function autopilotEverywhere() {
    if (!(await askConfirm({ title: t('admin.g.autopilot_all_title'), body: t('admin.g.autopilot_all_body'), confirm: t('admin.g.autopilot_all') }))) return;
    try {
      const r = await api<{ changed: number }>('/admin/games/autopilot-after-timeout', { method: 'POST' });
      toast(t('admin.g.autopilot_all_done', { n: r.changed }), 'good');
      await load(filter);
    } catch {
      error = t('err.generic');
    }
  }
  const toggle = (g: GameRow) => (open = open === g.id ? null : g.id);
  const players = (g: GameRow) => g.players.map((p) => (p.bot ? `${p.name} (${t('bot.badge')})` : p.name)).join(' · ');
  const deadline = (g: GameRow) => g.paused_at ? t('admin.g.paused_since', { when: formatDateTime(g.paused_at) }) : t(g.stuck === 'overdue' ? 'admin.g.expired' : 'admin.g.until', { when: formatDateTime(g.turn_deadline) });
  /** where a game is, in one line */
  function line(g: GameRow): string {
    if (g.archived_at) return t('admin.g.archived_on', { when: formatDateTime(g.archived_at) });
    if (g.status === 'active') {
      const parts = [t('admin.g.round', { n: g.round ?? 1 })];
      if (g.current_player) parts.push(t('admin.g.turn_of', { who: g.current_player }), deadline(g));
      if (g.stuck === 'idle') parts.push(t('admin.g.idle'));
      return parts.join(' · ');
    }
    if (g.status === 'finished') return g.winner ? t('admin.g.won', { who: g.winner, when: formatDateTime(g.finished_at) }) : '';
    return t('admin.g.created', { when: formatDateTime(g.created_at) });
  }
</script>

{#snippet name(g: GameRow)}
  <span>
    <span class="dots" aria-hidden="true">{#each g.board_colors.slice(0, 4) as c, i (i)}<i style:background={c}></i>{/each}</span>
    <strong>{g.name}</strong>
    {#if g.stuck}<span class="badge bad"><Icon name="alert" /> {t('admin.g.stuck')}</span>{/if}
    {#if g.paused_at}<span class="badge"><Icon name="pause" /> {t('game.paused_badge')}</span>
    {:else if g.all_autopilot}<span class="badge"><Icon name="moon" /> {t('admin.g.all_autopilot')}</span>{/if}
  </span>
{/snippet}
{#snippet fold(g: GameRow)}<span class="fold" class:open={open === g.id}><Icon name="next" /></span>{/snippet}
{#snippet noAutopilot(g: GameRow)}
  {#if g.status === 'active' && !g.autopilot_after_timeout}<span class="small">{t('admin.g.autopilot_missing')}</span>{/if}
{/snippet}

<section class="card stack" aria-label={t('admin.tab.games')}>
  {#if error}<p class="error" role="alert">{error}</p>{/if}
  <Filters label={t('admin.g.filters')} value={filter} onpick={pick}
    items={FILTERS.map((f) => ({ key: f, text: t(`admin.g.filter.${f}`), count: counts?.[f], alert: f === 'stuck' && !!counts?.stuck }))} />
  {#if filter === 'active' && rows.some((g) => !g.autopilot_after_timeout)}
    <p><button class="small secondary" onclick={autopilotEverywhere}>{t('admin.g.autopilot_all')}</button></p>
  {/if}
  {#if counts && rows.length === 0 && counts[filter] === 0}
    <p class="muted">{t('admin.g.empty')}</p>
  {:else if wide && rows.length}
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th scope="col">{t('admin.g.col.game')}</th>
            {#if running}
              <th scope="col" class="num">{t('admin.g.col.round')}</th><th scope="col">{t('admin.g.col.turn')}</th>
              <th scope="col">{t('admin.g.col.deadline')}</th><th scope="col">{t('admin.g.col.last')}</th>
            {:else}<th scope="col">{t('admin.col.state')}</th>{/if}
            <th scope="col"><span class="vh">{t('admin.col.actions')}</span></th>
          </tr>
        </thead>
        <tbody>
          {#each sorted as g (g.id)}
            <tr data-game-row={g.status}>
              <th scope="row"><button class="plain r" aria-expanded={open === g.id} onclick={() => toggle(g)}>
                {@render fold(g)}<span class="t">{@render name(g)}<span class="muted small">{players(g)}</span>{@render noAutopilot(g)}</span>
              </button></th>
              {#if running}
                <td class="num">{g.round ?? '—'}</td>
                <td>{g.current_player ?? '—'}</td>
                <td class:warn={g.stuck === 'overdue'}>{g.current_player ? deadline(g) : '—'}</td>
                <td class:warn={g.stuck === 'idle'}>{formatDateTime(g.last_activity_at)}</td>
              {:else}<td>{line(g)}</td>{/if}
              <td><a class="btn small secondary" href="{base}/games/{g.id}?admin={filter}" aria-label={t('admin.g.watch_label', { name: g.name })}>{t('admin.g.watch')}</a></td>
            </tr>
            {#if open === g.id}<tr class="unfolded"><td colspan={running ? 6 : 3}><GameBrief game={g} {filter} {wide} onchanged={() => load(filter)} /></td></tr>{/if}
          {/each}
        </tbody>
      </table>
    </div>
  {:else}
    <ul>
      {#each sorted as g (g.id)}
        <li data-game-row={g.status}>
          <button class="plain r" aria-expanded={open === g.id} onclick={() => toggle(g)}>
            <span class="t">
              {@render name(g)}
              {#if !running}<span class="muted small">{players(g)}</span>{/if}
              <span class={g.stuck ? 'warn' : 'muted'}>{line(g)}</span>
              {@render noAutopilot(g)}
            </span>
            {@render fold(g)}
          </button>
          {#if open === g.id}<GameBrief game={g} {filter} {wide} onchanged={() => load(filter)} />{/if}
        </li>
      {/each}
    </ul>
  {/if}
  {#if more}<button class="secondary" onclick={() => load(filter, true)}>{t('admin.g.more')}</button>{/if}
</section>

<style>
  p { margin: 0; }
  ul { list-style: none; margin: 0; padding: 0; }
  li + li { border-top: 1px solid var(--line); }
  .r { width: 100%; text-align: left; font-weight: 400; display: flex; align-items: center; gap: 12px; min-height: 60px; padding: 8px 0; color: var(--text); text-decoration: none; }
  .r:hover strong { text-decoration: underline; }
  .t { flex: 1; min-width: 0; display: grid; gap: 2px; overflow-wrap: anywhere; }
  .r .t > :is(.muted, .warn) { font-size: 0.92rem; }
  .warn { color: var(--bad); font-weight: 700; }
  .badge.bad { color: var(--bad); border-color: var(--bad); }
  .dots { display: inline-flex; gap: 2px; margin-right: 6px; vertical-align: middle; }
  .dots i { width: 8px; height: 8px; border-radius: 50%; display: block; }
  .table-wrap { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; }
  th, td { text-align: left; vertical-align: middle; padding: 8px 10px; border-bottom: 1px solid var(--line); }
  thead th { background: var(--surface-2); font-size: 0.88rem; }
  tbody th { font-weight: 400; }
  td:last-child { text-align: right; }
  .unfolded td { text-align: left; }
  tr:has(+ .unfolded) > * { border-bottom: 0; }
  .fold { display: inline-flex; flex: none; transition: transform 0.15s; }
  .fold.open { transform: rotate(90deg); }
  .num { text-align: right; font-variant-numeric: tabular-nums; }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
