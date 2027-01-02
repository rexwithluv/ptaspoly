<script lang="ts">
  /*
   * The numbers of one game (v3). They can be looked at while it is played; the prizes and how everybody's
   * worth went come when it is over.
   */
  import { onMount } from 'svelte';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import { APP_NAME } from '$lib/brand';
  import DiceSums from '$lib/components/DiceSums.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import PrizeList from '$lib/components/PrizeList.svelte';
  import SquareChip from '$lib/components/SquareChip.svelte';
  import WorthChart from '$lib/components/WorthChart.svelte';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { groupThousands, ptas } from '$lib/money';
  import { jailName } from '$lib/prizes';
  import type { Board, Game, GameNumbers, GameStats } from '$lib/types';

  const id = page.params.id;
  const admin = page.url.searchParams.has('admin');
  const src = admin ? `/admin/games/${id}` : `/games/${id}`;
  let game = $state<(Game & { board: Board }) | null>(null);
  let stats = $state<GameStats | null>(null);
  let error = $state<string | null>(null);
  onMount(async () => {
    try {
      [game, stats] = await Promise.all([api(src), api(`${src}/stats`)]);
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
    }
  });

  const jail = $derived(game ? jailName(game.board) : '');
  type Part = { key: string; icon: string; cols: [keyof GameNumbers, string][] };
  const parts = $derived.by((): Part[] => [
    { key: 'money', icon: 'coins', cols: [['rent', t('gs.rent')], ['rent_paid', t('gs.rent_paid')], ['top_rent', t('gs.top_rent')]] },
    { key: 'streets', icon: 'house', cols: [['bought', t('gs.bought')], ['built', t('gs.built')], ['mortgages', t('gs.mortgages')]] },
    { key: 'deals', icon: 'gavel', cols: [['auctions', t('gs.auctions')], ['trades', t('gs.trades')], ['taxes', t('gs.taxes')]] },
    { key: 'luck', icon: 'dice', cols: [['doubles', t('gs.doubles')], ['jailed', t('gs.jailed', { sq: jail })], ['cards', t('gs.cards')]] }
  ]);
  /** as they ended; while it is played, as they sit */
  const people = $derived.by(() => {
    if (!game || !stats) return [];
    const order = game.standings?.rows.map((r) => r.participant_id) ?? game.participants.map((p) => p.id);
    return order.flatMap((pid) => {
      const p = game!.participants.find((x) => x.id === pid), n = stats!.players.find((x) => x.participant_id === pid);
      return p && n ? [{ p, n }] : [];
    });
  });
  const most = (key: keyof GameNumbers) => Math.max(...people.map((x) => x.n[key]), 0);
</script>

<svelte:head><title>{t('gs.title')} · {APP_NAME}</title></svelte:head>

<div class="container stack stats">
  <a class="back" href="{base}/games/{id}{admin ? `?admin=${encodeURIComponent(page.url.searchParams.get('admin') ?? '')}` : ''}"><Icon name="back" /><span>{game?.name ?? ''}</span></a>
  <h1>{t('gs.title')}</h1>
  <ErrorBox message={error} />
  {#if game && stats}
    {#if stats.finished}
      <PrizeList {game} board={game.board} {stats} />
      {#if stats.worth.length > 1}
        <section class="card" aria-labelledby="h-worth">
          <h2 id="h-worth"><Icon name="coins" size="1.3em" /> {t('gs.evolution')}</h2>
          <WorthChart {game} worth={stats.worth} />
        </section>
      {/if}
    {:else}
      <p class="notice">{t('gs.later')}</p>
    {/if}
    <div class="parts">
      {#each parts as part (part.key)}
        <section class="card">
          <table>
            <caption><Icon name={part.icon} size="1.3em" /> {t(`gs.${part.key}`)}</caption>
            <thead><tr><th scope="col"><span class="vh">{t('gs.player')}</span></th>{#each part.cols as [key, label] (key)}<th scope="col">{label}</th>{/each}</tr></thead>
            <tbody>
              {#each people as { p, n } (p.id)}
                <tr class:me={p.is_me}>
                  <th scope="row"><span class="who"><Piece piece={p.piece} color={p.color} size={24} /><span>{p.name}{#if p.is_me}{` (${t('common.you')})`}{/if}</span></span></th>
                  {#each part.cols as [key] (key)}<td class="num" class:most={n[key] > 0 && n[key] === most(key)}>{groupThousands(n[key])}</td>{/each}
                </tr>
              {/each}
            </tbody>
          </table>
        </section>
      {/each}
      <!-- nobody rolled: nothing to tell about the board -->
      {#if stats.visited || stats.earned || stats.sums.some(Boolean)}
      <section class="card" aria-labelledby="h-squares">
        <h2 id="h-squares"><Icon name="board" size="1.3em" /> {t('gs.squares')}</h2>
        <dl>
          {#if stats.earned}<div><dt>{t('gs.earned')}</dt><dd><SquareChip board={game.board} squareId={stats.earned.square} /> {ptas(stats.earned.n)}</dd></div>{/if}
          {#if stats.visited}<div><dt>{t('gs.visited')}</dt><dd><SquareChip board={game.board} squareId={stats.visited.square} /> {t('gs.visits', { n: stats.visited.n })}</dd></div>{/if}
        </dl>
        {#if stats.sums.some(Boolean)}<DiceSums sums={stats.sums} />{/if}
      </section>
      {/if}
    </div>
  {/if}
</div>

<style>
  .stats { max-width: 720px; }
  .back { display: flex; align-items: center; gap: 6px; width: fit-content; min-height: 44px; margin-top: -8px; padding-right: 8px; color: var(--text); text-decoration: none; font-weight: 700; }
  .back:hover { text-decoration: underline; }
  .back + h1 { margin-top: 0; }
  .parts { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
  h2 { display: flex; align-items: center; gap: 10px; margin: 0 0 12px; }
  table { width: 100%; border-collapse: collapse; }
  caption { display: table-caption; text-align: left; margin-bottom: 6px; font-family: var(--f-display); font-size: 1.25rem; }
  caption :global(svg) { vertical-align: -0.2em; margin-right: 4px; }
  thead th { font-size: 0.82rem; line-height: 1.2; font-weight: 400; color: var(--muted); text-align: right; vertical-align: bottom; padding: 4px 0 6px 8px; width: 21%; }
  thead th:first-child { width: auto; }
  tbody th { text-align: left; font-weight: 400; padding: 6px 0; }
  .who { display: flex; align-items: center; gap: 8px; }
  .who span { min-width: 0; overflow-wrap: anywhere; }
  tbody tr { border-top: 1px solid var(--line); }
  td { text-align: right; padding: 6px 0 6px 8px; font-variant-numeric: tabular-nums; }
  .most { font-weight: 800; }
  .most::before { content: ''; display: inline-block; width: 7px; height: 7px; margin-right: 5px; border-radius: 50%; background: var(--accent); vertical-align: 1px; }
  .me th { font-weight: 800; }
  dl { margin: 0; }
  dl div { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 2px 12px; padding: 7px 0; border-top: 1px solid var(--line); }
  dl div:first-child { border-top: 0; }
  dd { margin: 0; font-weight: 700; }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  @media (min-width: 900px) {
    .stats { max-width: 1000px; }
    .parts { display: block; columns: 2; column-gap: 16px; }
    .parts .card { break-inside: avoid; margin-bottom: 16px; }
  }
</style>
