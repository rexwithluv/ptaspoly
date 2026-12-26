<script lang="ts">
  /*
   * «Tableros»: a board before playing. The game's own board with nobody on it (tap a square for its
   * title deed), what it has, the streets by group with every rent, the other squares and the cards,
   * folded away for whoever prefers the surprise.
   */
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { APP_NAME } from '$lib/brand';
  import { api, ApiError } from '$lib/api';
  import { dressPage } from '$lib/board-page';
  import NeonCentre from '$lib/components/NeonCentre.svelte';
  import { deckIcon } from '$lib/icons/square-icon';
  import { emptyState, mortgageOf, otherSquares, sortedCards, streetsByGroup, summary } from '$lib/boards';
  import BackLink from '$lib/components/BackLink.svelte';
  import BoardView from '$lib/components/Board.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import SquareSheet from '$lib/components/SquareSheet.svelte';
  import { errorMessage, i18n, loc, t } from '$lib/i18n/index.svelte';
  import { groupThousands, ptas } from '$lib/money';
  import ToneBadge from '$lib/components/ToneBadge.svelte';
  import { ui } from '$lib/theme.svelte';
  import type { Board, Square, Tone } from '$lib/types';

  type BoardOption = { id: string; name: Record<string, string>; default: boolean; tone?: Tone | null };

  let boards = $state<BoardOption[]>([]);
  // «Ocultar lo +18» (#23), unless it is the one you are looking at
  const shownBoards = $derived(boards.filter((b) => !ui.hide_adult || b.tone !== 'adult' || b.id === id));
  let board = $state<Board | null>(null);
  let error = $state<string | null>(null);
  let selected = $state<number | null>(null);
  const id = $derived(page.params.id ?? '');

  $effect(() => {
    api<BoardOption[]>('/boards').then((b) => (boards = b)).catch(() => {});
  });
  $effect(() => {
    const wanted = id;
    board = null;
    error = null;
    selected = null;
    api<Board>(`/boards/${encodeURIComponent(wanted)}`)
      .then((b) => { if (wanted === id) board = b; })
      .catch((err) => (error = errorMessage(err instanceof ApiError ? err.code : undefined)));
  });
  // the board's own words (#109, the USC says «revisión», not «Cruising») and colours
  $effect(() => dressPage(board));

  const empty = $derived(board ? emptyState(board) : null);
  const facts = $derived(board ? summary(board) : null);
  const groups = $derived(board ? streetsByGroup(board) : []);
  const others = $derived(board ? otherSquares(board) : []);
  const decks = $derived(board ? Object.values(board.decks) : []);
  const indexOf = (sq: Square) => board!.squares.indexOf(sq);
  const list = (ns: number[]) => ns.map(groupThousands).join(' · ');
  const whatHappens = (sq: Square) =>
    sq.type === 'transit' ? t('boards.transit_rents', { list: list(sq.rents ?? []) })
    : sq.type === 'utility' ? t('boards.utility_rents', { list: (sq.multipliers ?? []).join(` ${t('boards.or')} `) })
    : t('game.tax', { n: sq.amount });
</script>

<svelte:head><title>{board ? `${loc(board.name)} · ` : ''}{t('boards.title')} · {APP_NAME}</title></svelte:head>

<div class="container">
  <BackLink />
  <div class="head">
    <h1>{t('boards.title')}</h1>
    {#if shownBoards.length > 1}
      <nav class="tabs" aria-label={t('boards.title')}>
        {#each shownBoards as b (b.id)}
          <a href="{base}/boards/{b.id}" class="choice" class:on={b.id === id} aria-current={b.id === id ? 'page' : undefined}>{loc(b.name)}</a>
        {/each}
      </nav>
    {/if}
  </div>

  <ErrorBox message={error} />

  {#if board && empty && facts}
    <div class="layout">
      <section class="board-col">
        {#snippet hint()}<p class="hint">{t('boards.hint')}</p>{/snippet}
        <BoardView {board} state={empty} participants={[]} positions={{}} onselect={(i) => (selected = i)}>
          {#snippet center()}
            {#if board?.id === 'boyberry'}
              <NeonCentre decks={[deckIcon(board.squares, 'chance'), deckIcon(board.squares, 'community')]} children={hint} />
            {:else}
              <div class="logo"><svg class="seal" aria-hidden="true"><use href="#i-seal" /></svg>{APP_NAME}</div>
              {@render hint()}
            {/if}
          {/snippet}
        </BoardView>
      </section>

      <section class="side">
        <div class="card stack">
          <h2>{loc(board.name)}</h2>
          {#if board.tone}<ToneBadge tone={board.tone} />{/if}
          <p class="facts">
            <span>{t('boards.squares', { n: facts.squares })}</span>
            <span>{t('boards.streets_in_groups', { n: facts.streets, groups: facts.groups })}</span>
            <span>{t('boards.transits', { n: facts.transits })}</span>
            <span>{t('boards.utilities', { n: facts.utilities })}</span>
            <span>{t('boards.taxes', { n: facts.taxes })}</span>
            <span>{t('boards.prices', { min: facts.priceMin, max: facts.priceMax })}</span>
          </p>
          <a class="btn" href="{base}/games/new?board={board.id}">{t('boards.create')}</a>
        </div>

        <div class="card">
          <h2>{t('boards.streets')}</h2>
          <p class="muted small">{t('boards.streets_help')}</p>
          {#each groups as { group, streets } (group.id)}
            {@const gi = board.groups.indexOf(group) + 1}
            <h3 class="group"><span class="swatch" style="background: var(--g{gi}, {group.color})" aria-hidden="true"></span>{loc(group.name)}
              <small>{t('deed.build', { n: group.build_cost })}</small></h3>
            <table class="values streets">
              <thead><tr><th scope="col">{t('boards.col_street')}</th><th scope="col" class="num">{t('boards.col_price')}</th>
                <th scope="col" class="rents">{t('boards.col_rents')}</th><th scope="col" class="num">{t('boards.col_mortgage')}</th><td class="go"></td></tr></thead>
              <tbody>
                {#each streets as sq (sq.id)}
                  <tr class="opens">
                    <th scope="row"><button class="plain sq" onclick={() => (selected = indexOf(sq))}>{loc(sq.name)}</button></th>
                    <td class="num">{ptas(sq.price)}</td>
                    <td class="rents"><span class="rent-label">{t('boards.rent_line', { list: list(sq.rents ?? []) })}</span><span class="rent-list">{list(sq.rents ?? [])}</span></td>
                    <td class="num">{ptas(mortgageOf(sq))}</td>
                    <td class="go"><Icon name="next" /></td>
                  </tr>
                {/each}
              </tbody>
            </table>
          {/each}
        </div>

        {#if others.length}
          <div class="card">
            <h2>{t('boards.others')}</h2>
            <table class="values">
              <thead><tr><th scope="col">{t('boards.col_square')}</th><th scope="col" class="num">{t('boards.col_price')}</th><th scope="col">{t('boards.col_what')}</th><td class="go"></td></tr></thead>
              <tbody>
                {#each others as sq (sq.id)}
                  <tr class:opens={!!sq.price}>
                    <th scope="row">
                      {#if sq.price}<button class="plain sq" onclick={() => (selected = indexOf(sq))}>{loc(sq.name)}</button>{:else}{loc(sq.name)}{/if}
                    </th>
                    <td class="num">{sq.price ? ptas(sq.price) : ''}</td>
                    <td>{whatHappens(sq)}</td>
                    <td class="go">{#if sq.price}<Icon name="next" />{/if}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        {/if}

        {#if decks.length}
          <div class="card cards">
            <h2>{t('boards.cards')}</h2>
            <p class="muted small">{t('boards.cards_help')}</p>
            {#each decks as deck (deck.id)}
              <details>
                <summary>{t('boards.deck', { name: loc(deck.name), n: deck.cards.length })}</summary>
                <ol>{#each sortedCards(deck.cards, loc, i18n.locale) as card (card.id)}<li>{loc(card.text)}{#if card.alt}<span class="alt">{t('boards.card_alt')} {loc(card.alt)}</span>{/if}</li>{/each}</ol>
              </details>
            {/each}
          </div>
        {/if}
      </section>
    </div>

    {#if selected !== null}
      <SquareSheet {board} state={empty} participants={[]} index={selected} preview onclose={() => (selected = null)} />
    {/if}
  {:else if !error}
    <p class="muted loading">{t('common.loading')}</p>
  {/if}
</div>

<style>
  .head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; }
  .head h1 { margin: 0; }
  .tabs { display: flex; flex-wrap: wrap; gap: 10px 8px; }
  .tabs a {
    display: inline-flex; align-items: center; min-height: 44px; padding: 6px 14px; text-decoration: none;
  }
  .tabs a:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }

  .layout { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
  @media (min-width: 900px) {
    .layout { grid-template-columns: minmax(0, 1.35fr) minmax(320px, 1fr); align-items: start; }
    /* the board stays in view while you read the tables */
    .board-col { position: sticky; top: calc(var(--top-chrome, 72px) + 8px); }
  }
  .board-col { min-width: 0; }
  /* the tables follow the column's width, not the screen's: beside the board it can be narrow */
  .side { display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; min-width: 0; align-content: start; container-type: inline-size; }
  .side h2 { margin: 0 0 6px; font-size: 1.15rem; }

  .logo { font-family: var(--f-display); font-weight: var(--display-weight); font-size: clamp(1.1rem, 4vw, 2rem); display: flex; align-items: center; gap: 8px; }
  .seal { width: 1.3em; height: 1.3em; }
  .hint { color: var(--muted); font-size: clamp(0.75rem, 2.4vw, 0.95rem); text-align: center; max-width: 16em; margin: 8px 0 0; }

  .facts { display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 0; }
  .facts span { white-space: nowrap; }

  .group { display: flex; align-items: center; gap: 8px; margin: 16px 0 2px; font-size: 1rem; }
  .group small { margin-left: auto; font-weight: 400; color: var(--muted); font-size: 0.85rem; }
  .swatch { width: 18px; height: 18px; border-radius: 4px; border: 2px solid var(--board-line); flex: none; }

  .values { width: 100%; border-collapse: collapse; font-size: 0.92rem; }
  .values thead th { text-align: left; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); padding: 4px 6px; border-bottom: 1px solid var(--line); }
  .values th[scope='row'] { text-align: left; font-weight: 400; }
  .values td, .values th[scope='row'] { padding: 4px 6px; border-bottom: 1px solid var(--line); vertical-align: top; }
  .values .num { text-align: right; white-space: nowrap; font-family: var(--f-num); }
  /* a square with a title deed: the whole row opens it, with an arrow at its end. The name
     is the button, and its ::after stretches over the row so the tap can land anywhere on it */
  .values tr.opens { position: relative; cursor: pointer; }
  .values tr.opens:hover { background: var(--surface-2); }
  .values tr.opens > * { vertical-align: middle; }
  .values .sq { display: flex; align-items: center; justify-content: flex-start; width: 100%; min-height: 36px; color: var(--text); font-weight: 700; text-align: left; white-space: normal; overflow-wrap: anywhere; }
  .values .sq::after { content: ''; position: absolute; inset: 0; border-radius: var(--radius-sm); }
  /* no brightening or press-in: a filter or a transform would make the button the box its ::after
     stretches over, and the row would stop being part of it under the finger */
  .values .sq:is(:hover, :active) { filter: none; transform: none; }
  .values .sq:focus-visible { outline: none; }
  .values .sq:focus-visible::after { outline: 3px solid var(--focus); outline-offset: -3px; }
  .values .go { width: 1.6em; padding-left: 0; text-align: right; color: var(--muted); vertical-align: middle; }
  .rents { font-family: var(--f-num); white-space: nowrap; font-size: 0.85rem; }
  .rent-label { display: none; }
  /* a narrow column (phones, or beside the board on a small screen): the six rents go on a line of their own */
  @container (max-width: 459px) {
    .streets thead th.rents { display: none; }
    .streets tr { display: grid; grid-template-columns: minmax(0, 1fr) auto auto auto; column-gap: 12px; align-items: center; border-bottom: 1px solid var(--line); }
    .streets thead tr { border-bottom: 1px solid var(--line); }
    .streets thead th { border-bottom: none; }
    .streets td, .streets th[scope='row'] { border-bottom: none; }
    .streets td.rents { grid-column: 1 / -1; grid-row: 2; white-space: normal; color: var(--muted); padding-top: 0; }
    .rent-label { display: inline; }
    .rent-list { display: none; }
  }

  .cards details { border-top: 1px solid var(--line); padding: 4px 0; }
  .cards summary { cursor: pointer; font-weight: 800; padding: 10px 0; }
  .cards summary:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
  .cards .alt { display: block; margin-top: 2px; color: var(--muted); }
  .cards ol { margin: 4px 0 10px; padding-left: 1.4em; display: grid; gap: 6px; }
</style>
