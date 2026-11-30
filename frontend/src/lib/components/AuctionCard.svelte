<script lang="ts">
  import { api, ApiError } from '$lib/api';
  import { errorMessage, formatDateTime, loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { play } from '$lib/sound';
  import { toast } from '$lib/toast.svelte';
  import { ptas } from '$lib/money';
  import { CHIP } from '$lib/squares';
  import type { Auction, Board, Game } from '$lib/types';
  import RichText from './RichText.svelte';

  let { auction, game, board, onchanged }: { auction: Auction; game: Game; board: Board; onchanged: (g: Game) => void } = $props();
  const square = $derived(board.squares.find((s) => s.id === auction.square));
  const me = $derived(game.participants.find((p) => p.is_me));
  const myCash = $derived(game.state?.players.find((p) => p.id === me?.engine_id)?.cash ?? 0);
  const total = $derived(game.participants.filter((p) => p.status === 'active' || p.status === 'dormant').length);
  const min = $derived(auction.min_bid ?? 10);
  const answered = $derived(auction.my_bid != null);
  let open = $state(false);
  let amount = $state(0);
  let busy = $state(false);
  $effect(() => {
    if (!amount) amount = Math.min(myCash, Math.max(min, auction.my_bid?.amount ?? Math.round((square?.price ?? 100) * 0.6)));
  });

  async function send(value: number | null) {
    busy = true;
    try {
      const g = await api<Game>(`/games/${game.id}/auctions/${auction.key}/bid`, { method: 'POST', body: { amount: value } });
      play(value == null ? 'swish' : 'coin');
      open = false;
      onchanged(g);
    } catch (err) {
      play('error');
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
    } finally {
      busy = false;
    }
  }
</script>

<div class="auction card" class:answered>
  <div class="spread">
    <strong class="row title"><Icon name="gavel" /><RichText text={t('auction.heading', { sq: CHIP(auction.square) })} {board} /></strong>
    {#if square?.price}<span class="badge num">{t('game.price', { n: square.price })}</span>{/if}
  </div>
  <div class="spread small muted">
    <span>{t('auction.summary', { when: formatDateTime(auction.ends_at), n: auction.responded.length, total })}</span>
    {#if auction.my_bid}
      <span>{auction.my_bid.amount == null ? t('auction.pass') : t('auction.bid', { n: auction.my_bid.amount })} <Icon name="check" /></span>
    {/if}
  </div>
  {#if open}
    <p class="small muted">{t('auction.info', { when: formatDateTime(auction.ends_at), n: auction.responded.length, total })} {t('auction.secret')}</p>
    {#if myCash >= min}
      <div class="bid">
        <input type="range" min={min} max={myCash} step="5" bind:value={amount} aria-label={t('auction.your_bid')} />
        <output class="num">{ptas(amount)}</output>
      </div>
    {/if}
    <div class="row">
      {#if myCash >= min}<button class="small" disabled={busy} onclick={() => send(amount)}>{t('auction.bid', { n: amount })}</button>{/if}
      <button class="small secondary" disabled={busy} onclick={() => send(null)}>{t('auction.pass')}</button>
      <button class="small link" onclick={() => (open = false)}>{t('common.close')}</button>
    </div>
  {:else if me}
    <button class="small" class:secondary={answered} onclick={() => (open = true)}>
      {answered ? t('auction.change') : t('auction.your_bid')}
    </button>
  {/if}
</div>

<style>
  .auction { display: grid; gap: 6px; padding: 10px 12px; border-left: 4px solid var(--warn); }
  .auction.answered { border-left-color: var(--line); }
  .auction p { margin: 0; }
  .title { gap: 6px; }
  .bid { display: flex; align-items: center; gap: 10px; }
  .bid input { flex: 1; margin: 0; }
  .bid output { font-weight: 800; min-width: 3.5em; text-align: right; }
  .auction > button { justify-self: start; }
</style>
