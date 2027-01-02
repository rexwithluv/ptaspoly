<script lang="ts">
  import { api, ApiError } from '$lib/api';
  import { tick } from 'svelte';
  import { keyName } from '$lib/keys';
  import { ui } from '$lib/theme.svelte';
  import KeyHint from './KeyHint.svelte';
  import { bidCheck, quickBids, stepBid } from '$lib/auction';
  import { askConfirm } from '$lib/confirm.svelte';
  import { errorMessage, formatDateTime, loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { play } from '$lib/sound';
  import { toast } from '$lib/toast.svelte';
  import { CHIP } from '$lib/squares';
  import type { Auction, Board, Game } from '$lib/types';
  import RichText from './RichText.svelte';
  import SquareHints from './SquareHints.svelte';

  /*
   * A sealed auction (issue: the slider was awkward). What helps to decide first (would it complete
   * a group, rent, your money), then quick bids in big buttons, and always a field for an exact
   * amount with − / + (10 at a time; hold to go faster; arrow keys too, and Intro bids).
   */
  /** `line`: one of several, as a line of their list (AuctionList) instead of a card of its own */
  let { auction, game, board, onchanged, line = false, now = false, onopened, open = $bindable(false) }: { auction: Auction; game: Game; board: Board; onchanged: (g: Game) => void; line?: boolean; /** open it right away, to go on with the keyboard */ now?: boolean; onopened?: () => void; open?: boolean } = $props();
  const square = $derived(board.squares.find((s) => s.id === auction.square));
  const me = $derived(game.participants.find((p) => p.is_me));
  /** a practice game has no clock: it closes with your answer */
  const closes = $derived(t(game.practice ? 'auction.summary_open' : 'auction.summary', { when: formatDateTime(auction.ends_at), n: auction.responded.length, total: auction.total }));
  const myCash = $derived(game.state?.players.find((p) => p.id === me?.engine_id)?.cash ?? 0);
  const min = $derived(auction.min_bid ?? 10);
  const price = $derived(square?.price ?? 0);
  const answered = $derived(auction.my_bid != null);
  const quick = $derived(quickBids(price, myCash, min));
  let typed = $state('');
  let busy = $state(false);
  const check = $derived(bidCheck(typed, min, myCash));
  const chosen = $derived(quick.find((q) => q.amount === check.value && !check.problem)?.amount ?? null);
  const id = $derived(`bid-${auction.key}`);

  /** opened with the keyboard, its field takes the focus; with a finger it would bring up the phone's keyboard */
  function start(keyboard = false) {
    const initial = auction.my_bid?.amount ?? Math.round((price || 100) * 0.6 / 5) * 5;
    typed = String(Math.max(min, Math.min(myCash, initial)));
    open = true;
    if (keyboard) tick().then(() => (document.getElementById(id) ?? box?.querySelector<HTMLElement>('.pass'))?.focus());
  }
  $effect(() => {
    if (!now || !me) return;
    onopened?.();
    if (!answered && !open) start(true);
  });
  let box: HTMLElement | undefined = $state();
  /** the initial of «Pasar», anywhere in the form, also in the field: it only takes figures */
  function letters(e: KeyboardEvent) {
    if (!open || busy || !ui.shortcuts || keyName(e) !== t('key.pass')) return;
    e.preventDefault();
    send(null);
  }

  // − / +: one step per click (also from the keyboard or a screen reader); held down with a finger
  // or the mouse, it repeats and speeds up, and the click that ends the hold adds nothing more
  let timer: ReturnType<typeof setTimeout> | null = null;
  let held = false;
  const step = (delta: number) => (typed = String(stepBid(check.value, delta, min, myCash)));
  function hold(delta: number) {
    held = false;
    let n = 0;
    const again = () => { held = true; n++; step(n > 10 ? delta * 5 : delta); timer = setTimeout(again, 90); };
    timer = setTimeout(again, 400);
  }
  function release() {
    if (timer) clearTimeout(timer);
    timer = null;
  }
  function tap(delta: number) {
    if (!held) step(delta);
    held = false;
  }
  function keys(e: KeyboardEvent) {
    // Intro bids what is written, like the «Pujar» button (and like it, nothing if it is not valid)
    if (e.key === 'Enter' && !e.isComposing) {
      e.preventDefault();
      if (!e.repeat && !busy && !check.problem) send(check.value);
      return;
    }
    if (e.key !== 'ArrowUp' && e.key !== 'ArrowDown') return;
    e.preventDefault();
    step((e.key === 'ArrowUp' ? 10 : -10) * (e.shiftKey ? 10 : 1));
  }

  async function pick(amount: number, what: string) {
    if (what === 'all' && !(await askConfirm({ title: t('confirm.bid_all.title'), body: t('confirm.bid_all.body', { n: amount }), confirm: t('auction.bid', { n: amount }) }))) return;
    typed = String(amount);
  }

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

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div bind:this={box} onkeydown={letters} class="auction" class:card={!line} class:line class:answered>
  {#if line}
    <div class="one">
      <span class="what"><span class="sq"><RichText text={CHIP(auction.square)} {board} /></span>
      {#if auction.my_bid}
        <span class="small state">{auction.my_bid.amount == null ? t('auction.passed') : t('auction.bidded', { n: auction.my_bid.amount })} <Icon name="check" /></span>
      {:else if price}<span class="small muted num state">{t('common.pesetas', { n: price })}</span>{/if}
      </span>
      {#if me && !open}
        <button class="small" class:secondary={answered} onclick={(e) => start(e.detail === 0)}
          aria-label="{answered ? t('auction.change_short') : t('auction.your_bid')}: {square ? loc(square.name) : ''}">{answered ? t('auction.change_short') : t('auction.your_bid')}</button>
      {/if}
    </div>
    {#if open}<p class="small muted">{#if price}{t('game.price', { n: price })}{' · '}{/if}{closes}</p>{/if}
  {:else}
  <div class="spread">
    <strong class="row title"><Icon name="gavel" /><RichText text={t('auction.heading', { sq: CHIP(auction.square) })} {board} /></strong>
    {#if price}<span class="badge num">{t('game.price', { n: price })}</span>{/if}
  </div>
  <div class="spread small muted">
    <span>{closes}</span>
    {#if auction.my_bid}
      <span>{auction.my_bid.amount == null ? t('auction.pass') : t('auction.bid', { n: auction.my_bid.amount })} <Icon name="check" /></span>
    {/if}
  </div>
  {/if}
  {#if open}
    <p class="small muted">{t('auction.secret')}</p>
    {#if game.state}<SquareHints {board} state={game.state} me={me?.engine_id ?? null} squareId={auction.square} participants={game.participants} />{/if}
    <p class="small">{t('auction.cash', { n: myCash })}</p>
    {#if myCash >= min}
      {#if quick.length}
        <div class="quick" role="radiogroup" aria-label={t('auction.quick')}>
          {#each quick as q (q.amount)}
            <button type="button" role="radio" aria-checked={chosen === q.amount} class="choice" class:on={chosen === q.amount} onclick={() => pick(q.amount, q.what)}>
              <b class="num">{t('common.pesetas', { n: q.amount })}</b><small>{t(`auction.q.${q.what}`)}</small>
            </button>
          {/each}
        </div>
      {/if}
      <label class="small exact" for={id}>{t('auction.exact')}</label>
      <div class="stepper">
        <button type="button" class="secondary" aria-label={t('auction.less')} disabled={busy}
          onclick={() => tap(-10)} onpointerdown={() => hold(-10)} onpointerup={release} onpointerleave={release} onpointercancel={release}>−</button>
        <input {id} class="num" inputmode="numeric" enterkeyhint="send" autocomplete="off" bind:value={typed} onkeydown={keys} aria-keyshortcuts={ui.shortcuts ? `Enter ${t('key.pass')}` : undefined}
          aria-invalid={check.problem ? 'true' : undefined} aria-describedby="{id}-err {id}-left" />
        <button type="button" class="secondary" aria-label={t('auction.more')} disabled={busy}
          onclick={() => tap(10)} onpointerdown={() => hold(10)} onpointerup={release} onpointerleave={release} onpointercancel={release}>+</button>
      </div>
      <p class="err small" id="{id}-err" aria-live="polite">{#if check.problem}{t(`auction.err.${check.problem}`, { n: check.problem === 'too_high' ? myCash : min })}{/if}</p>
      <p class="small" id="{id}-left">{#if !check.problem}{t('auction.left', { left: myCash - check.value, diff: price ? check.value - price : 0, priced: !!price })}{/if}</p>
    {:else}
      <p class="small">{t('auction.cannot', { n: min })}</p>
    {/if}
    <div class="row">
      {#if myCash >= min}<button class="small" disabled={busy || !!check.problem} onclick={() => send(check.value)} aria-keyshortcuts={ui.shortcuts ? 'Enter' : undefined}>{check.problem ? t('auction.your_bid') : t('auction.bid', { n: check.value })}{#if ui.shortcuts}<KeyHint k="Enter" />{/if}</button>{/if}
      <button class="small secondary pass" disabled={busy} onclick={() => send(null)} aria-keyshortcuts={ui.shortcuts ? t('key.pass') : undefined}>{t('auction.pass')}{#if ui.shortcuts}<KeyHint k={t('key.pass')} />{/if}</button>
      <button class="small quiet" onclick={() => (open = false)}>{t('common.close')}</button>
    </div>
  {:else if me && !line}
    <button class="small" class:secondary={answered} onclick={(e) => start(e.detail === 0)}>
      {answered ? t('auction.change') : t('auction.your_bid')}
    </button>
  {/if}
</div>

<style>
  .auction { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; }
  .auction.card { padding: 10px 12px; border-left: 4px solid var(--warn); }
  .auction.line { padding: 5px 0; border-top: 1px solid var(--line); }
  .one { display: flex; align-items: center; gap: 8px; min-height: 40px; }
  /* the price, or your answer, goes under the name where both do not fit (a small phone) */
  .what { flex: 1; min-width: 0; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 2px 8px; }
  .one .state { white-space: nowrap; }
  .one button { margin: 0; flex: none; }
  .auction.card.answered { border-left-color: var(--line); }
  .auction p { margin: 0; }
  .title { gap: 6px; }
  .quick { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 8.5rem), 1fr)); gap: 10px 8px; }
  .quick button { display: grid; justify-items: start; gap: 0; text-align: left; min-height: 52px; padding: 6px 10px; margin: 0; }
  .quick button small { font-family: var(--f-body); font-weight: 400; text-transform: none; letter-spacing: 0; font-size: 0.8rem; }
  .exact { font-weight: 700; }
  .stepper { display: grid; grid-template-columns: 48px minmax(0, 1fr) 48px; gap: 6px; }
  .stepper button { margin: 0; padding: 0; min-height: 48px; font-size: 1.4rem; touch-action: manipulation; user-select: none; }
  .stepper input { margin: 0; min-width: 0; text-align: center; font-family: var(--f-num, var(--f-heading)); font-size: 1.5rem; font-weight: 700; }
  .err { color: var(--bad); font-weight: 700; min-height: 0; }
  .err:empty { display: none; }
</style>
