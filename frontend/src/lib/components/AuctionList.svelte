<script lang="ts">
  /*
   * The open auctions (#311). One alone is its own card, as always. Two or more share a card, one
   * line each, so they do not fill the screen: first the ones waiting for your answer, then the
   * answered ones, each group in the order of the board. The bid form opens under its line, one at
   * a time, and answering takes you to the next one waiting.
   */
  import { tick } from 'svelte';
  import { sortAuctions } from '$lib/auction';
  import { formatDateTime, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import type { Board, Game } from '$lib/types';
  import AuctionCard from './AuctionCard.svelte';

  /** `go`: the square whose bid opens by itself, once its auction is here. `bid`: one is open, and Enter is for it */
  let { game, board, onchanged, go = $bindable(null), bid = $bindable(false) }: { game: Game; board: Board; onchanged: (g: Game) => void; go?: string | null; bid?: boolean } = $props();
  const many = $derived(game.auctions.length > 1);
  const list = $derived(sortAuctions(game.auctions, board.squares));
  const bidding = $derived(game.participants.some((p) => p.is_me));
  const waiting = $derived(game.auctions.filter((a) => a.my_bid == null));
  const first = $derived(waiting.map((a) => a.ends_at).sort()[0]);
  let openKey = $state<string | null>(null);
  let box: HTMLElement | undefined = $state();
  $effect(() => { bid = list.some((a) => a.key === openKey); });

  /** the auction just answered, until the game on screen says so (it may play what it missed first) */
  let answering = $state<string | null>(null);
  function changed(key: string, g: Game) {
    if (many) answering = key;
    onchanged(g);
  }
  // the line has moved down and the button pressed is gone: go on from the first one still waiting
  // (or the list itself), unless you are already somewhere else
  $effect(() => {
    if (!answering) return;
    const mine = game.auctions.find((a) => a.key === answering);
    if (mine && mine.my_bid == null) return;
    answering = null;
    tick().then(() => {
      const at = document.activeElement;
      if (at && at !== document.body && !box?.contains(at)) return;
      const next = box?.querySelector<HTMLElement>('.auction:not(.answered) .one > button') ?? box;
      next?.focus({ preventScroll: true });
    });
  });
</script>

{#if list.length}
  <section class="auctions" class:card={many} aria-label={t('auction.many', { n: list.length })} bind:this={box} tabindex="-1">
    {#if many}
      <div class="head">
        <strong><Icon name="gavel" /> {t('auction.many', { n: list.length })}</strong>
        {#if bidding}<span class="small muted">{waiting.length ? t('auction.waiting', { n: waiting.length }) : t('auction.all_answered')}</span>{/if}
        {#if bidding && first && !game.practice}<span class="small muted first">{t('auction.first_closes', { when: formatDateTime(first) })}</span>{/if}
      </div>
    {/if}
    {#each list as auction (auction.key)}
      <AuctionCard {auction} {game} {board} line={many} now={go === auction.square} onopened={() => (go = null)} onchanged={(g) => changed(auction.key, g)}
        bind:open={() => openKey === auction.key, (v) => { if (v) openKey = auction.key; else if (openKey === auction.key) openKey = null; }} />
    {/each}
  </section>
{/if}

<style>
  .auctions { min-width: 0; outline-offset: 2px; }
  .auctions.card { display: grid; grid-template-columns: minmax(0, 1fr); gap: 0; padding: 10px 12px 4px; }
  .head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0 10px; padding-bottom: 6px; }
  .head strong { display: inline-flex; align-items: center; gap: 6px; }
  .first { flex-basis: 100%; }
</style>
