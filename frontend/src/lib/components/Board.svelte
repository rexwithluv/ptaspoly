<script lang="ts">
  import type { Snippet } from 'svelte';
  import { loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { iconOf } from '$lib/icons/square-icon';
  import { ui } from '$lib/theme.svelte';
  import type { Board, GameState, Participant, Square } from '$lib/types';
  import Piece from './Piece.svelte';

  let {
    board,
    state,
    participants,
    positions,
    activeId = null,
    hopping = null,
    flash = null,
    zoom = false,
    onselect,
    center
  }: {
    board: Board;
    state: GameState;
    participants: Participant[];
    /** where each token is drawn (engine id → square index); lets the page animate moves */
    positions: Record<string, number>;
    activeId?: string | null;
    hopping?: string | null;
    flash?: string | null;
    zoom?: boolean;
    onselect: (index: number) => void;
    center?: Snippet;
  } = $props();

  const SIDE = 10;
  const FR = [1.45, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1.45];
  const TOTAL = FR.reduce((a, b) => a + b, 0);
  const centreOf = (n: number) => ((FR.slice(0, n - 1).reduce((a, b) => a + b, 0) + FR[n - 1] / 2) / TOTAL) * 100;
  const SIDE_ROT = { bottom: '0deg', left: '-90deg', top: '180deg', right: '90deg' } as const;
  const PREFIXES = ['Rúa do ', 'Rúa da ', 'Rúa das ', 'Rúa dos ', 'Rúa ', 'Praza de ', 'Praza do ', 'Praza da ',
    'Praia de ', 'Praia da ', 'Paseo da ', 'Paseo de ', 'Monte ', 'Calle ', 'Plaza de '];

  function cell(i: number): { row: number; col: number; side: keyof typeof SIDE_ROT } {
    if (i <= SIDE) return { row: SIDE + 1, col: SIDE + 1 - i, side: 'bottom' };
    if (i <= 2 * SIDE) return { row: SIDE + 1 - (i - SIDE), col: 1, side: 'left' };
    if (i <= 3 * SIDE) return { row: 1, col: 1 + (i - 2 * SIDE), side: 'top' };
    return { row: 1 + (i - 3 * SIDE), col: SIDE + 1, side: 'right' };
  }

  function shortName(sq: Square): string {
    if (sq.short) return loc(sq.short);
    const name = loc(sq.name);
    const prefix = PREFIXES.find((p) => name.startsWith(p));
    return prefix ? name.slice(prefix.length) : name;
  }

  /**
   * Screen-reader name of a square: starts with exactly what is printed on it (WCAG 2.5.3),
   * then the full name, its group (colour is not the only clue) and its state.
   */
  function squareLabel(sq: Square, prop: { level: number; mortgaged: boolean } | undefined, owner: string | null, i: number): string {
    const visible = [shortName(sq)];
    if (sq.price && i % SIDE !== 0) visible.push(String(sq.price));
    if (i === 0) visible.push(`+${state.rules.salary}`);
    // 2 to 4 casiñas: one is drawn with the number beside it
    if (prop && prop.level > 1 && prop.level < 5) visible.push(String(prop.level));
    const extra: string[] = [];
    if (loc(sq.name) !== visible[0]) extra.push(loc(sq.name));
    const group = board.groups.find((g) => g.id === sq.group);
    if (group) extra.push(loc(group.name));
    if (owner) extra.push(t('game.owner', { name: owner }));
    if (prop?.mortgaged) extra.push(t('game.mortgaged'));
    else if (prop?.level) extra.push(t('game.level', { n: prop.level }));
    if (auctioned.has(sq.id)) extra.push(t('auction.title'));
    const here = state.players.filter((p) => !p.bankrupt && (positions[p.id] ?? p.position) === i).map((p) => byEngineId.get(p.id)?.name).filter(Boolean);
    if (here.length) extra.push(t('game.here', { names: here.join(', ') }));
    return [visible.join(' '), ...extra].join(', ');
  }

  const groupIndex = $derived(new Map(board.groups.map((g, i) => [g.id, i + 1])));
  const groupColor = (id?: string | null) => {
    if (!id) return undefined;
    const g = board.groups.find((x) => x.id === id);
    return `var(--g${groupIndex.get(id)}, ${g?.color ?? '#999'})`;
  };
  const byEngineId = $derived(new Map(participants.map((p) => [p.engine_id, p])));
  const auctioned = $derived(new Set(Object.values(state.auctions ?? {}).map((a) => a.square)));
  const rotation = $derived.by(() => {
    if (ui.view !== '3d') return '0deg';
    const pos = activeId != null ? positions[activeId] : undefined;
    return pos == null ? '0deg' : SIDE_ROT[cell(pos).side];
  });

  function tokenStyle(engineId: string): string {
    const index = positions[engineId] ?? 0;
    const c = cell(index);
    const here = state.players.filter((p) => !p.bankrupt && (positions[p.id] ?? 0) === index);
    const k = here.findIndex((p) => p.id === engineId);
    // several on one square: smaller, and spread no wider than the square
    const crowd = here.length;
    const scale = crowd > 3 ? 0.72 : crowd > 1 ? 0.86 : 1;
    const off = crowd > 1 ? (k - (crowd - 1) / 2) * Math.min(2.4, 7 / crowd) : 0;
    const p = byEngineId.get(engineId);
    // sit on the inner edge (the colour band) so the name stays readable
    const corner = index % SIDE === 0;
    const inward = corner ? 2.6 : 3.4;
    // corners: move diagonally towards the centre; sides: towards the inner edge
    const dx = corner ? (c.col === 1 ? inward : -inward) + off : c.side === 'left' ? inward : c.side === 'right' ? -inward : off;
    const dy = corner ? (c.row === 1 ? inward : -inward) : c.side === 'bottom' ? -inward : c.side === 'top' ? inward : off;
    return `left: calc(${centreOf(c.col)}% + ${dx}%); top: calc(${centreOf(c.row)}% + ${dy}%); --tc: ${p?.color ?? 'var(--accent)'}; --ts: ${scale}`;
  }
</script>

{#if board.squares.length === 4 * SIDE}
  <div class="board-wrap" class:zoom>
    <div class="board paper" role="group" aria-label={loc(board.name)} style="--rot: {rotation}">
      {#each board.squares as square, i (square.id)}
        {@const c = cell(i)}
        {@const prop = state.properties[square.id]}
        {@const owner = prop?.owner ? byEngineId.get(prop.owner) : null}
        {@const corner = i % SIDE === 0}
        <button
          type="button"
          class="sq {c.side} {square.type} paper"
          class:corner
          class:mortgaged={prop?.mortgaged}
          class:flash={flash === square.id}
          style="grid-row:{c.row};grid-column:{c.col};{square.group ? `--gc:${groupColor(square.group)};` : ''}{owner ? `--oc:${owner.color}` : ''}"
          onclick={() => onselect(i)}
          aria-label={squareLabel(square, prop, owner?.name ?? null, i)}
        >
          {#if square.group}<span class="band"></span>{/if}
          <span class="body">
            {#if !square.group}<Icon name={iconOf(square)} size={corner ? '2.9em' : c.side === 'left' || c.side === 'right' ? '1.5em' : '2.1em'} />{/if}
            <span class="name" class:long={shortName(square).length > 8} class:xlong={shortName(square).length > 11}>{shortName(square)}</span>
            {#if square.price && !corner}
              <!-- the buildings share the price's line: one casiña and the number, so a street never needs a row more -->
              <span class="price-row">
                <span class="price">{square.price}</span>
                {#if prop?.level}
                  <span class="levels" class:top={prop.level === 5} aria-hidden="true">
                    {#if prop.level === 5}<Icon name={board.voice === 'usc' ? 'hotel' : 'church'} size="1.3em" />{:else}<Icon name="house" size="1.05em" />{#if prop.level > 1}<span class="count">{prop.level}</span>{/if}{/if}
                  </span>
                {/if}
              </span>
            {/if}
            {#if corner && i === 0}<span class="price plus">+{state.rules.salary}</span>{/if}
          </span>
          {#if owner}<span class="owner" title={t('game.owner', { name: owner.name })}></span>{/if}
          {#if auctioned.has(square.id)}<span class="auction-tag" title={t('auction.title')}><Icon name="gavel" size="1.3em" /></span>{/if}
        </button>
      {/each}
      <div class="center paper">{@render center?.()}</div>
      <div class="tokens" aria-hidden="true">
        {#each state.players.filter((p) => !p.bankrupt) as p (p.id)}
          {@const part = byEngineId.get(p.id)}
          {#if part}
            <div class="token" class:active={p.id === activeId} class:hop={p.id === hopping} style={tokenStyle(p.id)}>
              <div class="stand"><Piece piece={part.piece} color={part.color} size={64} ring /></div>
            </div>
          {/if}
        {/each}
      </div>
    </div>
  </div>
{:else}
  <p class="muted">Board layout for {board.squares.length} squares is not supported yet.</p>
{/if}

<style>
  .board-wrap { position: relative; perspective: 1300px; container-type: inline-size; width: 100%; max-width: 720px; margin: 0 auto; }
  .board-wrap.zoom { overflow: auto; max-width: none; aspect-ratio: 1; touch-action: pan-x pan-y; border-radius: var(--board-radius); }
  .board-wrap.zoom .board { width: 190%; font-size: clamp(8px, 3.2cqw, 17px); }
  .board {
    display: grid; position: relative; aspect-ratio: 1; width: 100%;
    grid-template-columns: 1.45fr repeat(9, 1fr) 1.45fr; grid-template-rows: 1.45fr repeat(9, 1fr) 1.45fr;
    gap: var(--gap); background-color: var(--board-line); border: var(--frame-w) solid var(--board-frame);
    border-radius: var(--board-radius); overflow: hidden;
    font-size: clamp(5.5px, 1.72cqw, 11.5px);
    transition: transform 0.9s cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  /* tilted, the near edge comes closer and looks wider: at 0.8 the board still fits its column (e2e/layout.mjs) */
  :global(:root[data-view='3d']) .board { transform: rotateX(44deg) rotateZ(var(--rot)) scale(0.8); transform-style: preserve-3d; overflow: visible; }
  :global(:root[data-view='3d']) .tokens, :global(:root[data-view='3d']) .token { transform-style: preserve-3d; }
  :global(:root[data-view='3d']) .board-wrap { margin-block: -10% -8%; }

  .sq {
    all: unset; box-sizing: border-box; position: relative; cursor: pointer; min-width: 0; overflow: hidden;
    background-color: var(--sq-bg); color: var(--text); display: flex; flex-direction: column; align-items: center;
    justify-content: space-between; text-align: center; padding: 0 1px 2px;
  }
  .sq:focus-visible { outline: 2px solid var(--accent-2); z-index: 2; }
    .sq.corner { background-color: var(--corner-bg); justify-content: center; gap: 2px; }
  .band { width: 100%; height: 20%; flex-shrink: 0; background: var(--gc); }
  :global(:root[data-skin='rua']) .band { height: 9%; }
  :global(:root[data-skin='duro']) .band { height: 24%; }
  :global(:root[data-skin='tradicional']) .band { height: 24%; border-bottom: 1.5px solid var(--board-line); }
  .sq.top { flex-direction: column-reverse; padding: 2px 1px 0; }
  :global(:root[data-skin='tradicional']) .sq.top .band { border-bottom: 0; border-top: 1.5px solid var(--board-line); }
  .sq.left, .sq.right { flex-direction: row; padding: 1px 0; }
  .sq.left .body, .sq.right .body { gap: 0; }
  .sq.left { flex-direction: row-reverse; }
  .sq.left .band, .sq.right .band { width: 20%; height: 100%; }
  :global(:root[data-skin='rua']) .sq.left .band, :global(:root[data-skin='rua']) .sq.right .band { width: 9%; }
  :global(:root[data-skin='tradicional']) .sq.left .band { border-bottom: 0; border-left: 1.5px solid var(--board-line); }
  :global(:root[data-skin='tradicional']) .sq.right .band { border-bottom: 0; border-right: 1.5px solid var(--board-line); }
  .body { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 1px; min-width: 0; min-height: 0; padding: 1px; color: var(--icon); }
  .name {
    color: var(--text); font-family: var(--f-label); font-weight: var(--label-weight); text-transform: var(--label-case);
    letter-spacing: var(--label-track); line-height: 1.12; overflow-wrap: break-word; hyphens: auto; display: -webkit-box;
    /* room above capitals: the clamp clips at the padding box and would cut Ó, Ñ, Ç... */
    padding-block: 0.12em;
    -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
  }
  .corner .name { font-size: 1.05em; }
  .name.long { font-size: 0.88em; }
  .name.xlong { font-size: 0.78em; }
  :global(:root[data-skin='tradicional']) .name.long { font-size: 0.8em; }
  :global(:root[data-skin='tradicional']) .name.xlong { font-size: 0.72em; }
  .price { font-family: var(--f-num); font-size: 0.9em; color: var(--muted); font-variant-numeric: tabular-nums; }
  .price.plus { color: var(--good); font-weight: 800; }
  .price-row { display: flex; align-items: center; justify-content: center; gap: 0.25em; max-width: 100%; }
  .levels { display: flex; gap: 1px; justify-content: center; align-items: center; color: var(--good); }
  .levels.top { color: var(--bad); }
  .count { font-family: var(--f-num); font-weight: 800; font-size: 0.95em; line-height: 1; font-variant-numeric: tabular-nums; }
  .mortgaged::after { content: ''; position: absolute; inset: 0; background: var(--mortgage-stripes); pointer-events: none; }
  .owner { position: absolute; pointer-events: none; }
  :global(:root[data-skin='casina']) .owner, :global(:root[data-skin='burbuja']) .owner { inset: 0; border: 2.5px solid var(--oc); border-radius: 2px; }
  :global(:root[data-skin='rua']) .owner { width: 0.9em; height: 0.9em; border-radius: 50%; background: var(--oc); right: 2px; bottom: 2px; }
  :global(:root[data-skin='duro']) .owner { left: 0; right: 0; bottom: 0; height: 4px; background: var(--oc); }
  :global(:root[data-skin='tradicional']) .owner { width: 0; height: 0; border-style: solid; border-width: 0 1.4em 1.4em 0; border-color: transparent var(--oc) transparent transparent; right: 0; top: 0; }
  .auction-tag { position: absolute; left: 1px; top: 1px; color: var(--warn); background: var(--surface); border-radius: 50%; padding: 1px; display: flex; }
  .flash { animation: flash 1s ease; }
  @keyframes flash { 30% { filter: brightness(1.25) saturate(1.4); box-shadow: inset 0 0 0 3px var(--accent); } }

  .center {
    grid-row: 2 / 11; grid-column: 2 / 11; background-color: var(--center-bg); display: grid; place-items: center;
    align-content: center; gap: 5%; padding: 5%; text-align: center; position: relative; font-size: 14px; min-width: 0;
    overflow: hidden; /* nothing in the centre may cover the squares around it */
  }
  @container (max-width: 480px) { .center { font-size: 12px; gap: 4%; } }

  .tokens { position: absolute; inset: 0; pointer-events: none; z-index: 3; }
  .token { position: absolute; width: calc(5.4% * var(--ts, 1)); aspect-ratio: 1; transform: translate(-50%, -50%); transition: left 0.2s ease-out, top 0.2s ease-out; z-index: 2; }
  .token.active { z-index: 3; }
  .stand { width: 100%; height: 100%; transform-origin: 50% 100%; transition: transform 0.9s cubic-bezier(0.2, 0.8, 0.2, 1); }
  .stand :global(svg) { width: 100%; height: 100%; display: block; filter: drop-shadow(0 2px 2px rgb(0 0 0 / 0.3)); }
  .token.active .stand :global(svg) { animation: pulse 1.8s ease-in-out infinite; }
  @keyframes pulse { 50% { filter: drop-shadow(0 0 6px var(--tc)) drop-shadow(0 2px 2px rgb(0 0 0 / 0.3)); } }
  .token.hop .stand :global(svg) { animation: hop 0.22s ease-out; }
  @keyframes hop { 50% { transform: translateY(-55%) scale(1.12); } }
  :global(:root[data-view='3d']) .stand { transform: translateZ(10px) rotateZ(calc(-1 * var(--rot))) rotateX(-44deg) translateY(-35%) scale(1.35); }
  :global(:root[data-view='3d']) .stand :global(svg) { filter: none; }
</style>
