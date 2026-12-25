<script lang="ts">
  /* The first thing the administration sees: what waits for an answer, then how everything is. */
  import Icon from '$lib/components/Icon.svelte';
  import { formatDateTime, t } from '$lib/i18n/index.svelte';
  import type { Overview } from './types';

  let { overview, onrequests, onreports, onfeedback, onstuck }: {
    overview: Overview; onrequests: () => void; onreports: () => void; onfeedback: () => void; onstuck: () => void;
  } = $props();

  type Todo = { key: string; n: number; help: string; go?: () => void };
  const todo = $derived(([
    { key: 'requests', n: overview.access_requests.pending, help: t('admin.todo.requests_help'), go: onrequests },
    { key: 'reports', n: overview.reports?.open ?? 0, help: t('admin.todo.reports_help'), go: onreports },
    { key: 'feedback', n: overview.feedback?.open ?? 0, help: t('admin.todo.feedback_help'), go: onfeedback },
    { key: 'stuck', n: overview.stuck_games.count, go: onstuck,
      help: overview.stuck_games.count > 1 ? t('admin.todo.stuck_more', { name: overview.stuck_games.first, n: overview.stuck_games.count - 1 }) : overview.stuck_games.first ?? '' },
    // nothing to press here: they go out by themselves when the worker is back
    { key: 'notices', n: overview.worker.stuck_notifications, help: t('admin.todo.notices_help') }
  ] satisfies Todo[] as Todo[]).filter((x) => x.n > 0));
  const { users, games, worker, last_24h } = $derived(overview);
  const behind = $derived(worker.overdue_turns > 0 || worker.stuck_notifications > 0);
</script>

{#snippet line(x: Todo)}
  <span class="n">{x.n}</span>
  <span class="t"><strong>{t(`admin.todo.${x.key}`, { n: x.n })}</strong><span class="muted">{x.help}</span></span>
{/snippet}
{#snippet tile(icon: string, title: string, value: string | number, lines: string[])}
  <div class="tile">
    <h3><Icon name={icon} />{title}</h3>
    <p class="v">{value}</p>
    {#each lines as l (l)}<p class="muted">{l}</p>{/each}
  </div>
{/snippet}

<section class="card" aria-labelledby="todo">
  <h2 id="todo">{t('admin.todo')}</h2>
  {#if todo.length}
    <ul>
      {#each todo as x (x.key)}
        <li>{#if x.go}<button class="plain r" onclick={x.go}>{@render line(x)}<Icon name="next" size="1.3em" /></button>{:else}<div class="r">{@render line(x)}</div>{/if}</li>
      {/each}
    </ul>
  {:else}
    <p class="ok"><Icon name="check" size="1.3em" />{t('admin.todo.none')}</p>
  {/if}
</section>

<section aria-labelledby="how">
  <h2 id="how" class="vh">{t('admin.how')}</h2>
  <div class="tiles">
    {@render tile('people', t('admin.t.users'), users.total, [t('admin.t.users_week', { n: users.active_7d }),
      t('admin.t.users_new', { n: users.new_7d }), t('admin.t.users_verified', { n: users.verified }), ...(users.disabled ? [t('admin.t.users_off', { n: users.disabled })] : [])])}
    {@render tile('dice', t('admin.tab.games'), games.active, [t('admin.t.games_active'), t('admin.t.games_lobby', { n: games.lobby }), t('admin.t.games_done', { n: games.finished })])}
    {@render tile('bell', t('admin.t.notices'), worker.stuck_notifications || t('admin.t.notices_ok'), [...(worker.stuck_notifications ? [t('admin.t.notices_stuck')] : []),
      ...(worker.last_notification_sent_at ? [t('admin.t.notices_last', { when: formatDateTime(worker.last_notification_sent_at) })] : []), t('admin.t.notices_failed', { n: last_24h.failed_notifications })])}
    {@render tile('shield', t('admin.t.security'), last_24h.failed_logins, [t('admin.t.logins', { n: last_24h.failed_logins })])}
  </div>
</section>

<div>
  <p class={behind ? 'behind' : 'ok'}><Icon name={behind ? 'alert' : 'check'} size="1.3em" /><span>{behind ? t('admin.s_worker_bad', { turns: worker.overdue_turns, notices: worker.stuck_notifications }) : t('admin.s_worker_ok')}</span></p>
  <p class="muted small">{t('admin.s_version', { v: overview.version, m: overview.migration ?? '—' })}</p>
</div>

<style>
  h2 { margin: 0; font-size: 1.2rem; }
  p { margin: 0; }
  ul { list-style: none; margin: 6px 0 0; padding: 0; }
  li + li { border-top: 1px solid var(--line); }
  .r { display: flex; align-items: center; gap: 12px; width: 100%; min-height: 62px; padding: 9px 0; text-align: left; color: var(--text); font-weight: 400; }
  .n {
    flex: none; display: grid; place-items: center; min-width: 40px; height: 40px; padding: 0 6px; border-radius: var(--radius-sm);
    background: var(--accent); color: var(--accent-ink); font-family: var(--f-num); font-weight: 700; font-size: 1.2rem;
  }
  .t { flex: 1; min-width: 0; display: grid; overflow-wrap: anywhere; }
  .tiles { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  .tile { border: var(--card-bw) solid var(--card-edge); border-radius: var(--radius); background: var(--surface); box-shadow: var(--shadow); padding: 12px; display: grid; gap: 2px; align-content: start; }
  .tile h3 { margin: 0; display: flex; align-items: center; gap: 7px; font-size: 0.95rem; }
  .tile p { font-size: 0.92rem; line-height: 1.3; }
  .tile .v { font-family: var(--f-display); font-weight: var(--display-weight); font-size: 1.8rem; line-height: 1.2; }
  .ok, .behind { display: flex; align-items: center; gap: 8px; }
  .ok :global(svg) { color: var(--good); }
  .behind { color: var(--bad); font-weight: 700; }
  section > .ok { margin-top: 8px; }
  .ok + .small, .behind + .small { margin-top: 6px; }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  @media (min-width: 900px) { .tiles { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
</style>
