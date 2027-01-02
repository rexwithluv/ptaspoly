<script lang="ts">
  import { APP_NAME } from '$lib/brand';
  import InviteApp from '$lib/components/InviteApp.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { onMount } from 'svelte';
  import { base } from '$app/paths';
  import { api, ApiError } from '$lib/api';
  import { errorMessage, formatDateTime, t, timeLeft as leftText } from '$lib/i18n/index.svelte';
  import { session } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';
  import { turns, waitsForYou, type GameRow } from '$lib/turns.svelte';

  /*
   * Your games (issues #21, #22): what needs you first, then what is running, rooms waiting for
   * players and, folded away, the finished ones. Filters with counts and a search box. The layout
   * keeps the list fresh (live stream), so this page only arranges it.
   */
  type Filter = 'all' | 'turn' | 'active' | 'lobby' | 'finished';
  const FILTERS: Filter[] = ['all', 'turn', 'active', 'lobby', 'finished'];
  const KEY = 'ptaspoly.games-filter';

  /* finished games beyond the first page (#21): loaded on demand with "show more" */
  const FINISHED_PAGE = 20;
  let older = $state<GameRow[]>([]);
  let moreFinished = $state<boolean | null>(null);
  let loadingMore = $state(false);
  const games = $derived(turns.loaded ? [...turns.games, ...older.filter((o) => !turns.games.some((g) => g.id === o.id))] : null);
  const waiting = $derived(games?.filter(waitsForYou).length ?? 0);

  let filter = $state<Filter>('all');
  let query = $state('');
  let showFinished = $state(false);
  let now = $state(Date.now());

  const kind = (g: GameRow): Exclude<Filter, 'all'> =>
    waitsForYou(g) ? 'turn' : g.status === 'active' ? 'active' : g.status === 'lobby' ? 'lobby' : 'finished';
  const fold = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
  const matching = $derived.by(() => {
    const q = fold(query.trim());
    if (!games || !q) return games ?? [];
    return games.filter((g) => fold(g.name).includes(q) || g.players.some((p) => fold(p).includes(q)));
  });
  const counts = $derived.by(() => {
    const c: Record<Filter, number> = { all: 0, turn: 0, active: 0, lobby: 0, finished: 0 };
    for (const g of matching) { c.all += 1; c[kind(g)] += 1; }
    return c;
  });
  const sections = $derived(
    (['turn', 'active', 'lobby', 'finished'] as const)
      .filter((k) => filter === 'all' || filter === k)
      .map((k) => ({ key: k, games: matching.filter((g) => kind(g) === k) }))
      .filter((s) => s.games.length)
  );

  const finishedLoaded = $derived(games?.filter((g) => kind(g) === 'finished').length ?? 0);
  const mayHaveMore = $derived(moreFinished ?? finishedLoaded >= FINISHED_PAGE);
  async function loadMore() {
    loadingMore = true;
    try {
      const page = await api<{ games: GameRow[]; more: boolean }>(`/games/finished?offset=${finishedLoaded}`);
      older = [...older, ...page.games];
      moreFinished = page.more;
    } catch (e) {
      toast(errorMessage(e instanceof ApiError ? e.code : undefined), 'error');
    } finally {
      loadingMore = false;
    }
  }

  function choose(f: Filter) {
    filter = f;
    try { localStorage.setItem(KEY, f); } catch { /* ignore */ }
  }

  /** a little board: the first four colour groups around a paper centre */
  const thumb = (g: GameRow) => {
    const c = (g.board_colors ?? []).filter(Boolean);
    const pick = [c[0], c[2] ?? c[1], c[4] ?? c[0], c[6] ?? c[3]].map((x) => x ?? 'var(--line)');
    return `conic-gradient(${pick[0]} 0 25%, ${pick[1]} 0 50%, ${pick[2]} 0 75%, ${pick[3]} 0)`;
  };

  const timeLeft = (g: GameRow) => (g.turn_deadline ? leftText(new Date(g.turn_deadline.endsWith('Z') ? g.turn_deadline : g.turn_deadline + 'Z').getTime() - now) : '');

  onMount(() => {
    try {
      const saved = localStorage.getItem(KEY) as Filter | null;
      if (saved && FILTERS.includes(saved)) filter = saved;
    } catch { /* ignore */ }
    const tick = setInterval(() => (now = Date.now()), 60_000);
    return () => clearInterval(tick);
  });
</script>

<svelte:head><title>{waiting ? `(${waiting}) ` : ''}{APP_NAME}</title></svelte:head>

<div class="container page">
  <div class="head">
    <h1>{t('games.title')}</h1>
    <span class="row head-actions">
      <a class="btn secondary find" href="{base}/games/public">{t('public.title')}</a>
      <a class="btn new" href="{base}/games/new" aria-label={t('games.new')}><span aria-hidden="true">＋</span><span class="label">{t('games.new')}</span></a>
    </span>
  </div>

  <aside class="tools">
    {#if games && games.length > 3}
      <label class="search">
        <span class="sr">{t('games.search_label')}</span>
        <input type="search" bind:value={query} placeholder={t('games.search')} autocomplete="off" />
      </label>
    {/if}
    {#if games && games.length}
      <div class="filters" role="group" aria-label={t('games.filters')}>
        {#each FILTERS as f (f)}
          <button class="chip choice" class:on={filter === f} class:hot={f === 'turn' && counts.turn > 0} aria-pressed={filter === f}
            onclick={() => choose(f)}>
            {t(`games.filter.${f}`)} <span class="n">{counts[f]}{(f === 'finished' || f === 'all') && mayHaveMore ? '+' : ''}</span>
          </button>
        {/each}
      </div>
    {/if}
  </aside>

  <div class="main">
    {#if games === null}
      <p class="muted loading">{t('common.loading')}</p>
    {:else if games.length === 0}
      <div class="card center stack"><p>{t('games.empty')}</p><p><a class="btn secondary" href="{base}/games/public">{t('games.empty_find')}</a></p></div>
    {:else if !sections.length}
      <p class="muted">{t('games.none_match')}</p>
    {:else}
      {#each sections as s (s.key)}
        <section class="section" aria-labelledby="sec-{s.key}">
          <h2 id="sec-{s.key}" class:hot={s.key === 'turn'}>{t(`games.filter.${s.key}`)}</h2>
          {#if s.key === 'finished' && filter === 'all' && !showFinished}
            <button class="secondary" onclick={() => (showFinished = true)}>{t('games.show_finished', { n: mayHaveMore ? `${s.games.length}+` : s.games.length })}</button>
          {:else}
            <ul class="list" class:wide={s.key === 'turn'}>
              {#each s.games as g (g.id)}
                <li>
                  <a class="card game {s.key}" href="{base}/games/{g.id}">
                    <span class="thumb" aria-hidden="true" style="background: {thumb(g)}"><span class="paper">{#if g.board_emblem}<Icon name={g.board_emblem} />{/if}</span></span>
                    <span class="info">
                      <strong class="name">{g.name}</strong>
                      <span class="muted small">
                        {#if s.key === 'turn' && g.turn_deadline}{timeLeft(g)}{' · '}{/if}
                        {#if s.key === 'active' && g.current_player && !g.practice && !g.paused}{t('games.waiting_for', { name: g.current_player })}{' · '}{/if}
                        {#if s.key === 'active' && g.turn_deadline}{t('games.deadline', { when: formatDateTime(g.turn_deadline) })}{' · '}{/if}
                        {#if g.winner}{t('games.winner', { name: g.winner })}{' · '}{/if}
                        {g.players.join(', ')}
                      </span>
                      {#if g.my_cash != null && g.my_rank}
                        <span class="small standing">{t('games.standing', { cash: g.my_cash, rank: g.my_rank, of: g.players_in, g: session.me?.address })}</span>
                      {/if}
                      {#if g.unread || g.unread_messages || g.open_auctions || g.incoming_trades || g.autopilot || g.paused || g.practice}
                        <span class="row flags">
                          {#if g.practice}<span class="badge">{t('practice.badge')}</span>{/if}
                          {#if g.paused}<span class="badge"><Icon name="pause" size="1em" />{t('game.paused_badge')}</span>{/if}
                          {#if g.autopilot}<span class="badge auto"><Icon name="dice" size="1em" />{t('game.autopilot_badge')}</span>{/if}
                          {#if g.unread}<span class="badge info">{t('games.unread', { n: g.unread })}</span>{/if}
                          {#if g.unread_messages}<span class="badge">{t('games.messages', { n: g.unread_messages })}</span>{/if}
                          {#if g.open_auctions}<span class="badge warn">{t('games.auctions', { n: g.open_auctions })}</span>{/if}
                          {#if g.incoming_trades}<span class="badge turn">{t('games.trades', { n: g.incoming_trades })}</span>{/if}
                        </span>
                      {/if}
                    </span>
                    {#if s.key === 'turn'}<span class="btn play">{t('games.play')}</span>{/if}
                  </a>
                </li>
              {/each}
            </ul>
            {#if s.key === 'finished' && ((mayHaveMore && !query.trim()) || filter === 'all')}
              <div class="row">
                {#if mayHaveMore && !query.trim()}
                  <button class="secondary" onclick={loadMore} disabled={loadingMore}>{t('games.more_finished')}</button>
                {/if}
                {#if filter === 'all'}
                  <button class="quiet" onclick={() => (showFinished = false)}>{t('games.hide_finished')}</button>
                {/if}
              </div>
            {/if}
          {/if}
        </section>
      {/each}
    {/if}
  </div>

  <div class="invite stack">
      <InviteApp label={t('games.invite_friend')} small />
    </div>
</div>

<style>
  .page { display: grid; gap: 14px; grid-template-columns: minmax(0, 1fr); grid-template-areas: 'head' 'tools' 'main' 'invite'; }
  .head { grid-area: head; }
  .tools { grid-area: tools; }
  .main { grid-area: main; }
  .invite { grid-area: invite; justify-self: start; }
  .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .head h1 { margin: 0; }
  .head-actions { gap: 8px; justify-content: flex-end; }
  .tools { display: grid; gap: 10px; align-content: start; }
  .search input { margin: 0; }
  .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  /* filters wrap onto a second line on narrow screens instead of hiding in a sideways scroll */
  .filters { display: flex; flex-wrap: wrap; gap: 10px 8px; }
  /* the look of a filter is in app.css (.choice); here only its size */
  :global(:root[data-skin]) button.chip.chip {
    min-height: 40px; padding: 6px 14px; white-space: nowrap; font-size: 0.85rem;
  }
  /* it is your turn somewhere: in colour and bold, besides its number */
  :global(:root[data-skin]) button.chip.chip.chip.hot { color: var(--accent); font-weight: 800; }
  .chip .n { opacity: 0.85; font-variant-numeric: tabular-nums; }
  .main { display: grid; gap: 18px; align-content: start; min-width: 0; }
  .section { display: grid; gap: 8px; }
  .section h2 {
    margin: 0; font-family: var(--f-label); font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted);
  }
  .section h2.hot { color: var(--accent); }
  .list { list-style: none; padding: 0; margin: 0; display: grid; gap: 10px; }
  .game { display: flex; align-items: center; gap: 12px; color: inherit; text-decoration: none; transition: transform 0.15s ease; }
  .game:hover { transform: translateY(-2px); }
  .game.turn { border: 2px solid var(--accent); }
  .game.lobby { border-style: dashed; }
  .info { flex: 1; min-width: 0; display: grid; gap: 2px; }
  .thumb {
    flex: none; width: 52px; height: 52px; border: 3px solid var(--board-frame, var(--text)); border-radius: var(--board-radius, 4px);
    position: relative; box-sizing: border-box;
  }
  .thumb > span { position: absolute; inset: 7px; background: var(--center-bg, var(--surface-2)); display: grid; place-items: center; }
  .thumb > span :global(svg) { width: 24px; height: 24px; }
  .game.lobby .thumb, .game.finished .thumb { opacity: 0.55; }
  .standing { color: var(--text); font-weight: 700; }
  .game.turn { box-shadow: var(--shadow); }
  .name { overflow-wrap: anywhere; }
  .flags { margin-top: 4px; gap: 6px; justify-content: flex-start; }
  .flags .badge { flex: none; }
  .section > button { justify-self: start; }
  .play { flex: none; pointer-events: none; }
  /* a small phone with very large letters: the button goes below, instead of off the screen */
  .list li { container-type: inline-size; }
  @container (max-width: 17.9rem) { .game { flex-wrap: wrap; } .info { flex-basis: 60%; } .play { margin-left: 64px; } }
  @media (min-width: 900px) {
    .page { grid-template-columns: 240px minmax(0, 1fr); column-gap: 24px; grid-template-areas: 'head head' 'tools main' 'invite main'; grid-template-rows: auto auto 1fr; }
    .tools { position: sticky; top: var(--top-chrome, 72px); }
    .filters { flex-direction: column; overflow: visible; }
    :global(:root[data-skin]) button.chip.chip { justify-content: space-between; }
    .list.wide { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .list:not(.wide) { grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); }
  }
  /* on a phone, the two buttons share a row under the title */
  @media (max-width: 480px) {
    .head { flex-direction: column; align-items: stretch; }
    .head-actions { display: grid; grid-template-columns: 1fr 1fr; }
    .head-actions .btn { padding-inline: 8px; }
  }
</style>
