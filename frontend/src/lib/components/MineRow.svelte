<script lang="ts">
  /*
   * «Lo mío» (#151, proposal A): your money, your saved cards and, per colour group, which of its
   * streets are yours. Phrasing content only: it sits inside the button under the board.
   * Not by colour alone: a square per street (filled if yours, hollow if not, striped if mortgaged),
   * the count as text, and a check plus a heavier border on a complete group.
   */
  import Piece from './Piece.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { groupTally, kindTally } from '$lib/mine';
  import { groupColor } from '$lib/squares';
  import { loc, t } from '$lib/i18n/index.svelte';
  import { ptas } from '$lib/money';
  import type { Board, GameState } from '$lib/types';

  let { board, state, player, name, piece, color, cash, cards }: {
    board: Board; state: GameState; player: string; name: string; piece: string; color: string; cash: number; cards: number;
  } = $props();

  const tally = $derived(groupTally(board, state, player));
  // transport and utilities, after the colours: they have no colour, so their own icon instead
  const kinds = $derived(kindTally(board, state, player));
</script>

<span class="mine">
  <span class="top">
    <Piece {piece} {color} size={26} />
    <span class="name">{name}</span><span class="vh">{` (${t('common.you')})`}</span>
    <span class="cash num">{ptas(cash)}</span>
    {#if cards}
      <span class="cards"><Icon name="ticket" /><span aria-hidden="true">{cards}</span><span class="vh">{t('game.cards_held', { n: cards })}</span></span>
    {/if}
  </span>
  {#if tally.length || kinds.length}
    <span class="chips">
      {#each tally as g (g.group.id)}
        <span class="chip" class:full={g.complete}>
          <span class="boxes" aria-hidden="true">{#each g.streets as s (s.id)}<i style="--c:{groupColor(board, g.group.id)}" class:no={!s.mine} class:mort={s.mortgaged}></i>{/each}</span>
          <span class="vh">{loc(g.group.name)}</span>
          <span class="num">{g.have}/{g.total}</span>
          {#if g.complete}<Icon name="check" /><span class="vh">{t('mine.complete')}</span>{/if}
          {#if g.mortgaged}<span class="vh">{t('mine.mortgaged', { n: g.mortgaged })}</span>{/if}
        </span>
      {/each}
      {#each kinds as k (k.kind)}
        <span class="chip kind" class:full={k.complete}>
          {#if k.icon}<Icon name={k.icon} />{/if}
          <span class="boxes" aria-hidden="true">{#each k.squares as s (s.id)}<i style="--c:var(--text)" class:no={!s.mine} class:mort={s.mortgaged}></i>{/each}</span>
          <span class="vh">{t(`mine.${k.kind}`)}</span>
          <span class="num">{k.have}/{k.total}</span>
          {#if k.complete}<Icon name="check" /><span class="vh">{t('mine.complete')}</span>{/if}
          {#if k.mortgaged}<span class="vh">{t('mine.mortgaged', { n: k.mortgaged })}</span>{/if}
        </span>
      {/each}
    </span>
  {:else}
    <span class="none">{t('mine.none')}</span>
  {/if}
</span>

<style>
  .mine {
    flex: 1 1 100%; display: flex; flex-direction: column; gap: 6px; min-width: 0; padding: 8px 10px;
    background: var(--surface); border: 2px solid var(--accent); border-radius: var(--radius-sm, 6px); color: var(--text);
  }
  .top { display: flex; align-items: center; gap: 8px; }
  .name { font-weight: 700; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
    text-decoration: underline; text-decoration-thickness: 2px; text-underline-offset: 3px; }
  .cash { margin-left: auto; font-family: var(--f-num); font-weight: 800; font-size: 1.25rem; line-height: 1.1; white-space: nowrap; }
  .cards { white-space: nowrap; display: inline-flex; align-items: center; gap: 3px; font-family: var(--f-num); font-weight: 800; }
  .chips { display: flex; flex-wrap: wrap; gap: 4px; }
  .chip {
    display: inline-flex; align-items: center; gap: 4px; padding: 2px 7px 2px 5px; border: 1px solid var(--line); border-radius: var(--radius-tag);
    background: var(--surface-2, var(--surface)); font-family: var(--f-num); font-weight: 800; font-size: 0.8rem; line-height: 1.25;
  }
  .chip.full { border: 2px solid var(--text); padding: 1px 6px 1px 4px; }
  .chip :global(svg) { width: 0.95em; height: 0.95em; }
  .chip.kind :global(svg:first-child) { width: 1.15em; height: 1.15em; }
  .boxes { display: inline-flex; gap: 2px; }
  .boxes i { display: block; width: 9px; height: 12px; border-radius: 2px; background: var(--c); box-shadow: inset 0 0 0 1px rgb(0 0 0 / 0.3); }
  .boxes i.no { background: none; box-shadow: inset 0 0 0 1.5px var(--c); }
  .boxes i.mort { background: repeating-linear-gradient(45deg, var(--c) 0 2px, transparent 2px 4px); }
  .none { font-size: 0.85rem; color: var(--muted); }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
