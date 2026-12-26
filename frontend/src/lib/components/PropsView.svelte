<script lang="ts">
  /*
   * Your properties, to look at (#184). Chosen in Ajustes; the list stays as the default.
   *  - deeds: each group is a row of small title deeds (it slides on a phone), with a gap for what you lack.
   *  - cards: the same with what you can do now on each one; groups of three or four are a row that slides.
   *  - table: a pile per group, as on a real table; a tap on a pile opens its deeds.
   * Not by colour alone: names, counts, «Hipotecada» and «Grupo completo» are always written.
   */
  import { iconOf, topBuildingIcon } from '$lib/icons/square-icon';
  import Icon from '$lib/icons/Icon.svelte';
  import GroupBuild from './GroupBuild.svelte';
  import Piece from './Piece.svelte';
  import SquareActions from './SquareActions.svelte';
  import { ptas } from '$lib/money';
  import { loc, t } from '$lib/i18n/index.svelte';
  import { propGroups, rentNow, type PropGroup, type PropItem } from '$lib/propsview';
  import { groupColor, unmortgageCost } from '$lib/squares';
  import type { Board, Game } from '$lib/types';

  let { game, board, me, view, busy = false, cantrade = false, onact, onopen, onpropose }: {
    game: Game; board: Board; me: string; view: 'deeds' | 'cards' | 'table'; busy?: boolean; cantrade?: boolean;
    onact: (type: string, square: string) => void; onopen: (square: string) => void; onpropose: (to: number, square: string) => void;
  } = $props();

  const st = $derived(game.state!);
  const groups = $derived(propGroups(board, st, me));
  const who = (engineId: string) => game.participants.find((p) => p.engine_id === engineId);
  let opened = $state<string | null>(null);

  const title = (g: PropGroup) => (g.group ? loc(g.group.name) : t(`mine.${g.kind}`));
  const colorOf = (g: PropGroup) => (g.group ? groupColor(board, g.group.id) : 'var(--surface-2)');
  const missing = (g: PropGroup) => {
    const list = g.items.filter((i) => !i.mine);
    return t('props.missing', { n: list.length, list: list.map((i) => loc(i.square.name)).join(', ') });
  };
  const complete = (g: PropGroup) => t(!g.group ? 'props.full_kind' : g.mortgaged ? 'props.full_mortgaged' : 'props.full');
  function rent(i: PropItem) {
    const r = rentNow(board, st, i.square);
    return !r ? t('props.no_rent') : 'amount' in r ? ptas(r.amount) : t('props.times_dice', { n: r.times });
  }
  /** the saved cards (they leave the deck while you keep them): their text comes from the board */
  const held = $derived.by(() => {
    const ids = st.players.find((p) => p.id === me)?.jail_cards ?? [];
    const all = Object.values(board.decks).flatMap((d) => d.cards);
    return ids.map((id, n) => ({ key: `${id}-${n}`, text: loc(all.find((c) => c.id === id)?.text) }));
  });
</script>

{#snippet head(g: PropGroup)}
  <div class="ghead">
    <h3>{#if g.group}<i class="swatch" style="--c:{colorOf(g)}"></i>{:else}<Icon name={g.items.find((i) => i.mine)?.square.icon ?? 'train'} />{/if}{title(g)}</h3>
    <span class="muted small">{t('props.of', { have: g.have, total: g.items.length })}</span>
    {#if g.complete}<span class="small full"><Icon name="star" />{complete(g)}</span>{:else}<span class="small muted">{missing(g)}</span>{/if}
  </div>
{/snippet}

{#snippet buildAll(g: PropGroup)}
  {@const step = g.group && game.group_builds?.[g.group.id]}
  {#if step}<GroupBuild {board} group={g.group!.id} {step} {busy} {onact} />{/if}
{/snippet}

{#snippet face(g: PropGroup, i: PropItem)}
  <span class="band" style="--c:{colorOf(g)}">
    {#if !g.group && i.square.icon}<Icon name={i.square.icon} size="1.5em" />{/if}
    <b>{loc(i.square.name)}</b>
  </span>
  <span class="body">
    {#if i.mortgaged}
      <span class="tag"><Icon name="coins" size="1em" />{t('game.mortgaged')}</span>
      <span class="small on-paper">{t('props.no_rent')}</span>
      {#if view === 'deeds'}<span class="small on-paper"><b>{t('props.lift', { n: unmortgageCost(i.square, st.rules) })}</b></span>{/if}
    {:else}
      <span class="small muted">{t('props.charges')}</span>
      <strong class="rent num">{rent(i)}</strong>
      {#if g.group}
        <span class="small level">
          {#if i.level === 5}<Icon name={topBuildingIcon(board.voice)} />{:else}{#each { length: i.level } as _, n (n)}<Icon name="house" size="1em" />{/each}{/if}
          {i.level ? t('game.level', { n: i.level }) : t('props.no_houses')}
        </span>
      {/if}
    {/if}
  </span>
{/snippet}

{#snippet deed(g: PropGroup, i: PropItem, actions: boolean)}
  {#if i.mine}
    {@const acts = game.square_actions[i.square.id] ?? []}
    <div class="deed paper" class:down={i.mortgaged}>
      <button type="button" class="plain open" onclick={() => onopen(i.square.id)}>{@render face(g, i)}</button>
      {#if actions && acts.length}
        <div class="does"><SquareActions {board} state={st} squareId={i.square.id} actions={acts} {busy} {onact} /></div>
      {/if}
    </div>
  {:else}
    {@const owner = i.other ? who(i.other) : undefined}
    <div class="deed gap">
      <button type="button" class="plain open" onclick={() => onopen(i.square.id)}>
        <b class="small">{loc(i.square.name)}</b>
        <span class="small muted whose">{#if owner}<Piece piece={owner.piece} color={owner.color} size={18} /> {t('props.of_other', { name: owner.name })}{:else}{t('props.is_free', { n: i.square.price ?? 0 })}{/if}</span>
      </button>
      {#if owner && cantrade && i.tradeable}
        <button type="button" class="small secondary" aria-label={t('props.propose_for', { sq: loc(i.square.name) })} onclick={() => onpropose(owner.id, i.square.id)}><Icon name="swap" />{t('props.propose')}</button>
      {/if}
    </div>
  {/if}
{/snippet}

<div class="view stack {view}">
  {#if view === 'table'}
    <div class="piles">
      {#each groups as g (g.key)}
        {@const layers = Math.min(g.have, 3) - 1}
        {@const isOpen = opened === g.key}
        <button type="button" class="plain pile" aria-expanded={isOpen} aria-controls={isOpen ? `pile-${g.key}` : undefined} style="--c:{colorOf(g)}; --n:{layers}" onclick={() => (opened = isOpen ? null : g.key)}>
          {#each { length: layers } as _, n (n)}<i class="under" style="--k:{n}" aria-hidden="true"></i>{/each}
          <span class="deed top paper">
            <span class="band">{#if !g.group}<Icon name={g.items.find((i) => i.mine)?.square.icon ?? 'train'} size="1.3em" />{/if}<b>{title(g)}</b></span>
            <span class="body">
              <span class="marks"><span class="bits" aria-hidden="true">{#each g.items as i (i.square.id)}<i class:no={!i.mine} class:mort={i.mine && i.mortgaged}></i>{/each}</span><span class="small muted">{t('props.of', { have: g.have, total: g.items.length })}</span></span>
              {#if g.complete}<span class="small full"><Icon name="star" size="1em" />{t('mine.complete')}</span>{:else}<span class="small muted">{missing(g)}</span>{/if}
              {#if g.mortgaged}<span class="small"><Icon name="coins" size="1em" /> {t('mine.mortgaged', { n: g.mortgaged })}</span>{/if}
            </span>
          </span>
        </button>
        {#if isOpen}
          <section class="opened" id="pile-{g.key}" aria-label={title(g)}>
            {@render head(g)}
            {@render buildAll(g)}
            <div class="grid">{#each g.items as i (i.square.id)}{@render deed(g, i, true)}{/each}</div>
          </section>
        {/if}
      {/each}
    </div>
  {:else}
    {#each groups as g (g.key)}
      <section class="group" aria-label={title(g)}>
        {@render head(g)}
        {#if view === 'deeds'}
          <div class="slide" data-slides>{#each g.items as i (i.square.id)}{@render deed(g, i, false)}{/each}</div>
        {:else}
          {@render buildAll(g)}
          <!-- three or four stay in one row, which slides if it does not fit: in rows of two a single group filled a phone -->
          <div class={g.items.length > 2 ? 'slide one-row' : 'grid'} data-slides={g.items.length > 2 ? '' : undefined}>{#each g.items as i (i.square.id)}{@render deed(g, i, true)}{/each}</div>
        {/if}
      </section>
    {/each}
  {/if}
  {#if held.length}
    <section class="group">
      <h3><Icon name="ticket" />{t('props.your_cards')}</h3>
      {#each held as c (c.key)}
        <div class="saved paper"><span class="pic"><Icon name={iconOf(board.squares.find((s) => s.type === 'go_to_jail') ?? { type: 'go_to_jail' })} size="1.8em" /></span><span><b>{t('game.cards_held', { n: 1 })}</b>{#if c.text}<span class="small muted">«{c.text}»</span>{/if}</span></div>
      {/each}
    </section>
  {/if}
</div>

<style>
  .view { gap: 18px; }
  .group, .opened { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; }
  h3 { margin: 0; font-size: 1rem; display: inline-flex; align-items: center; gap: 6px; }
  .ghead { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 8px; }
  .swatch { width: 14px; height: 14px; border-radius: 3px; background: var(--c); border: 1.5px solid var(--text); flex: none; }
  .full { display: inline-flex; align-items: center; gap: 4px; font-weight: 700; }
  /* a row that slides on a phone and wraps where there is room */
  .slide { display: flex; gap: 10px; overflow-x: auto; padding: 4px 4px 8px; scroll-snap-type: x proximity; scroll-padding-left: 4px; }
  /* narrow enough for the next one to show at the edge: there is more to the side */
  .slide > .deed { flex: none; width: 132px; scroll-snap-align: start; }
  @media (min-width: 900px) {
    .slide { display: grid; grid-template-columns: repeat(auto-fill, minmax(128px, 1fr)); overflow: visible; padding: 0; }
    .slide > .deed { width: auto; }
  }
  /* with their buttons: one row at any width. As wide as in the grid, so a button takes one line, and
     the row reaches the edge of the panel for the next card to show */
  .slide.one-row { display: flex; overflow-x: auto; margin: 0 -16px 0 -4px; padding: 4px 16px 8px 4px; }
  .slide.one-row > .deed { flex: 1 0 152px; width: auto; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(140px, 100%), 1fr)); gap: 10px; }
  .deed { display: flex; flex-direction: column; min-width: 0; border: 2px solid var(--text); border-radius: var(--radius-sm); overflow: hidden; background: var(--sq-bg); color: var(--text); }
  .open { flex: 1; display: flex; flex-direction: column; align-items: stretch; justify-content: flex-start; gap: 0; width: 100%; min-height: 120px; padding: 0; text-align: left; font-weight: 400; color: var(--text); white-space: normal; }
  /* a card keeps its colours under the pointer: the name says it opens */
  :is(.open, .pile):is(:hover, :active) { filter: none; transform: none; }
  :is(.open, .pile):hover .band b, .gap .open:hover b { text-decoration: underline; }
  .open:focus-visible { outline: 3px solid var(--focus); outline-offset: -3px; }
  .band { display: flex; align-items: center; justify-content: center; gap: 4px; min-height: 46px; padding: 6px; background: var(--c); border-bottom: 2px solid var(--text); text-align: center; }
  /* the name on a paper label, so it reads on any group colour (as on the title deed) */
  .band b { background: var(--sq-bg); padding: 0 6px; border-radius: 3px; font-family: var(--f-display); font-weight: var(--display-weight); font-size: 0.95rem; line-height: 1.25; min-width: 0; overflow-wrap: anywhere; }
  .body { flex: 1; display: grid; align-content: start; justify-items: start; gap: 4px; padding: 8px; }
  .rent { font-size: 1.2rem; }
  .level { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 2px; }
  .does { padding: 6px 4px; border-top: 1px solid var(--line); background: var(--sq-bg); }
  .does :global(.acts) { display: grid; }
  .does :global(button) { width: 100%; min-height: 40px; padding: 6px 2px; font-size: 0.78rem; letter-spacing: 0; white-space: normal; }
  /* mortgaged: face down, with the same stripes as its square on the board */
  :global(:root) .deed.down { background-image: var(--mortgage-stripes); } /* over the paper grain of Tradicional */
  .down .band { background: none; }
  .on-paper { background: var(--sq-bg); padding: 0 4px; border-radius: 3px; }
  .tag { display: inline-flex; align-items: center; gap: 3px; font-family: var(--f-label, var(--f-heading)); font-size: 0.72rem; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.04em; border: 1.5px solid var(--text); border-radius: 4px; padding: 0 6px; background: var(--surface); }
  /* what you lack: an empty place on the table */
  .gap { border: 2px dashed var(--control); background: none; }
  .gap .open { align-items: center; justify-content: center; gap: 4px; padding: 8px; text-align: center; min-height: 80px; }
  .whose { display: inline-flex; align-items: center; justify-content: center; gap: 4px; }
  .gap .secondary { margin: 0 4px 6px; min-height: 40px; padding: 6px 2px; font-size: 0.78rem; letter-spacing: 0; white-space: normal; }
  .piles { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(140px, 100%), 1fr)); grid-auto-flow: dense; gap: 12px; align-items: start; }
  .opened { grid-column: 1 / -1; padding: 10px 0; border-block: 2px solid var(--line); }
  .pile { position: relative; display: block; width: 100%; padding: calc(var(--n) * 5px) 0 0 calc(var(--n) * 6px); text-align: left; font-weight: 400; color: var(--text); white-space: normal; border-radius: var(--radius-sm); }
  .under { position: absolute; top: calc(var(--k) * 5px); left: calc(var(--k) * 6px); right: calc((var(--n) - var(--k)) * 6px); height: 40px; border: 2px solid var(--text); border-radius: var(--radius-sm); background: var(--c); }
  .top { position: relative; }
  .pile[aria-expanded='true'] .top { box-shadow: 0 0 0 3px var(--focus); }
  .marks { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 4px 6px; }
  .bits { display: inline-flex; gap: 3px; }
  .bits i { width: 18px; height: 8px; border-radius: 2px; border: 1.5px solid var(--text); background: var(--c); }
  .bits i.no { background: none; border-style: dashed; }
  .bits i.mort { background: var(--mortgage-stripes); }
  .saved { display: flex; align-items: center; gap: 10px; max-width: 380px; padding: 10px; border: 2px solid var(--text); border-radius: var(--radius-sm); background: var(--sq-bg); }
  .saved > span:last-child { display: grid; gap: 2px; }
  .pic { flex: none; display: grid; place-items: center; width: 44px; height: 60px; border: 1.5px solid var(--text); border-radius: 6px; background: var(--surface-2); }
</style>
