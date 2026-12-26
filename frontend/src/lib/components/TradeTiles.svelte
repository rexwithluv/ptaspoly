<script lang="ts">
  import { loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { groupColor } from '$lib/squares';
  import { groupedSquares } from '$lib/trade';
  import type { Board, GameState, Square } from '$lib/types';

  /** Properties to put in a trade, by colour group: tap to choose, tap again to take out. */
  let { board, st, squares, chosen, ontoggle }: {
    board: Board; st: GameState; squares: Square[]; chosen: string[]; ontoggle: (id: string) => void;
  } = $props();
</script>

{#each groupedSquares(board, squares) as g (g.key)}
  <div class="grp">
    <span class="gname">
      {#if g.group}<i style="--c:{groupColor(board, g.group.id)}"></i>{loc(g.group.name)}{:else}<Icon name={g.kind === 'transit' ? 'train' : 'bulb'} />{t(`trade.${g.kind}`)}{/if}
    </span>
    <div class="tiles">
      {#each g.squares as sq (sq.id)}
        {@const on = chosen.includes(sq.id)}
        <button type="button" class="plain tile" class:on aria-pressed={on} style="--c:{groupColor(board, sq.group)}" onclick={() => ontoggle(sq.id)}>
          <span class="tname">{loc(sq.name)}{#if st.properties[sq.id]?.mortgaged}<span class="mort">{t('game.mortgaged')}</span>{/if}</span>
          <span class="tprice num">{sq.price}</span>
          {#if on}<Icon name="check" />{/if}
        </button>
      {/each}
    </div>
  </div>
{/each}

<style>
  .grp { display: grid; gap: 4px; }
  .gname { display: flex; align-items: center; gap: 6px; font-size: 0.78rem; font-weight: 800; color: var(--muted); }
  .gname i { width: 10px; height: 12px; border-radius: 2px; background: var(--c); box-shadow: inset 0 0 0 1px rgb(0 0 0 / 0.3); }
  .tiles { display: flex; flex-wrap: wrap; gap: 6px; }
  :global(:root[data-skin]) .tiles .tile {
    flex: 1 1 140px; display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 4px 10px 4px 12px; position: relative;
    border: 1.5px solid var(--line); border-radius: var(--radius-sm, 6px); background: var(--surface); color: var(--text);
    font-weight: 700; font-size: 0.88rem; text-align: left; overflow: hidden;
  }
  :global(:root[data-skin]) .tiles .tile::before { content: ''; position: absolute; left: 0; top: 0; bottom: 0; width: 6px; background: var(--c); }
  :global(:root[data-skin]) .tiles .tile.on { border: 2.5px solid var(--text); padding: 3px 9px 3px 11px; background: var(--surface-2); }
  .tname { flex: 1; min-width: 0; }
  .mort { display: block; font-weight: 400; font-size: 0.75rem; color: var(--muted); }
  .tprice { font-family: var(--f-num); font-weight: 800; color: var(--muted); }
</style>
