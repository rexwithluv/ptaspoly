<script lang="ts">
  /*
   * Trades (#183). Proposing one: on a phone, in steps (who, what you give, what you ask, send);
   * on a computer, the whole table at once. The same pieces and the same state in both.
   * Offers: a card each, with what you get and give, what it does to the colour groups and a status
   * that says it in words and with an icon, never by colour alone.
   */
  import { onMount, untrack } from 'svelte';
  import { askConfirm } from '$lib/confirm.svelte';
  import { ptas } from '$lib/money';
  import { CHIP_RE, CHIP, groupColor } from '$lib/squares';
  import { groupedSquares, tradeable, tradeHints, type TradeHint } from '$lib/trade';
  import RichText from './RichText.svelte';
  import { api, ApiError } from '$lib/api';
  import { errorMessage, formatDateTime, loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { play } from '$lib/sound';
  import { toast } from '$lib/toast.svelte';
  import type { Board, Game, Participant, TradeOffer, TradeSide } from '$lib/types';
  import Piece from './Piece.svelte';
  import BotBadge from './BotBadge.svelte';

  let { game, board, onchanged, propose = null, onproposed }: {
    game: Game; board: Board; onchanged: (g?: Game) => void;
    /** open the form already asking this person for this square (from «Propiedades», #184) */
    propose?: { to: number; square: string } | null; onproposed?: () => void;
  } = $props();

  const PHONE_QUERY = '(max-width: 899px)';
  let phone = $state(typeof matchMedia === 'function' && matchMedia(PHONE_QUERY).matches);
  onMount(() => {
    const mq = matchMedia(PHONE_QUERY);
    const update = () => (phone = mq.matches);
    mq.addEventListener('change', update);
    return () => mq.removeEventListener('change', update);
  });

  const STEP = 10;
  const empty = (): TradeSide => ({ cash: 0, squares: [], jail_cards: 0 });
  let offers = $state<TradeOffer[]>([]);
  let composing = $state(false);
  let counterOf = $state<string | null>(null);
  let target = $state<number | null>(null);
  let give = $state<TradeSide>(empty());
  let receive = $state<TradeSide>(empty());
  let note = $state('');
  let busy = $state(false);
  let step = $state(1);
  /** a fair deal the server worked out for the square asked for: looking for it, found (as it came) or none */
  let suggestion = $state<'loading' | 'none' | { give: TradeSide; receive: TradeSide } | null>(null);
  const found = $derived(suggestion !== null && typeof suggestion === 'object' ? suggestion : null);
  const untouched = $derived(found !== null && JSON.stringify([give, receive]) === JSON.stringify([found.give, found.receive]));

  const st = $derived(game.state!);
  const me = $derived(game.participants.find((p) => p.is_me)!);
  const others = $derived(game.participants.filter((p) => !p.is_me && (p.status === 'active' || p.status === 'dormant')));
  const targetP = $derived(game.participants.find((p) => p.id === target) ?? null);
  const firstStep = $derived(others.length > 1 ? 1 : 2);
  const player = (engineId: string) => st.players.find((p) => p.id === engineId);
  const part = (pid: number) => game.participants.find((p) => p.id === pid);
  const nameOf = (pid: number) => part(pid)?.name ?? '—';
  const sqName = (id: string) => loc(board.squares.find((s) => s.id === id)?.name);
  const cashOf = (p: Participant | null) => (p ? player(p.engine_id)?.cash ?? 0 : 0);
  const cardsOf = (p: Participant | null) => (p ? player(p.engine_id)?.jail_cards.length ?? 0 : 0);
  const hasSomething = (s: TradeSide) => s.squares.length > 0 || s.cash > 0 || s.jail_cards > 0;
  /** this game asks for something from each side (new games): with one side empty it is a gift */
  const oneSided = $derived(!!st.rules.two_sided_trades && (!hasSomething(give) || !hasSomething(receive)));

  async function load() {
    offers = await api<TradeOffer[]>(`/games/${game.id}/trades`).catch(() => offers);
  }
  $effect(() => {
    void game.activity;
    load();
  });

  function start(to: number | null = null, counter: TradeOffer | null = null) {
    composing = true;
    counterOf = counter?.id ?? null;
    target = counter ? counter.from : (to ?? (others.length === 1 ? others[0].id : null));
    // a counter-offer starts from the mirror of the offer received, ready to review
    give = counter ? { ...counter.receive, squares: [...counter.receive.squares] } : empty();
    receive = counter ? { ...counter.give, squares: [...counter.give.squares] } : empty();
    note = '';
    suggestion = null;
    step = counter ? 4 : target == null ? 1 : 2;
  }
  $effect(() => {
    if (!propose) return;
    const { to, square } = propose;
    untrack(() => {
      start(to);
      receive = { ...empty(), squares: [square] };
      onproposed?.();
      void suggest(square);
    });
  });
  /** start from a deal that suits both, to review and change; without one, the form is there as always */
  async function suggest(square: string) {
    suggestion = 'loading';
    const r = await api<{ offer: { to: number; give: TradeSide; receive: TradeSide } | null }>(
      `/games/${game.id}/trades/suggestion?square=${encodeURIComponent(square)}`).catch(() => ({ offer: null }));
    if (suggestion !== 'loading') return;
    if (!r.offer) { suggestion = 'none'; return; }
    target = r.offer.to;
    give = { ...r.offer.give, squares: [...r.offer.give.squares] };
    receive = { ...r.offer.receive, squares: [...r.offer.receive.squares] };
    suggestion = r.offer;
    step = 4;
  }
  function choose(pid: number) {
    if (pid !== target) { receive = empty(); suggestion = null; }
    target = pid;
    if (phone && step === 1) step = 2;
  }
  function toggle(side: TradeSide, id: string) {
    side.squares = side.squares.includes(id) ? side.squares.filter((x) => x !== id) : [...side.squares, id];
  }
  const clamp = (v: number, max: number) => Math.max(0, Math.min(max, Math.round(Number.isFinite(v) ? v : 0)));

  async function run(fn: () => Promise<void>) {
    busy = true;
    try {
      await fn();
    } catch (err) {
      play('error');
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
    } finally {
      busy = false;
      await load();
    }
  }
  const send = () => run(async () => {
    const sent = await api<TradeOffer>(`/games/${game.id}/trades`, { method: 'POST', body: { to: target, give, receive, note: note || null, counter_of: counterOf } });
    composing = false;
    // a bot (#250) answers at once: yes, no, or the same trade for another sum
    if (sent.status === 'accepted') toast(t('trade.done'), 'good');
    else if (sent.status === 'countered') toast(t('trade.bot_countered', { name: nameOf(sent.to) }), 'info', 6000);
    else if (sent.status === 'rejected') toast(t('trade.bot_rejected', { name: nameOf(sent.to) }), 'info', 6000);
    else toast(t('trade.sent'), 'good');
    onchanged();
  });
  const accept = async (o: TradeOffer) => {
    const ok = await askConfirm({
      title: t('confirm.trade_accept.title'),
      body: t('confirm.trade_accept.body', { name: nameOf(o.from), get: plain(summary(o.give)), give: plain(summary(o.receive)) }),
      confirm: t('trade.accept')
    });
    if (ok) await doAccept(o);
  };
  const doAccept = (o: TradeOffer) => run(async () => {
    const r = await api<{ game: Game }>(`/trades/${o.id}/accept`, { method: 'POST' });
    play('coin');
    toast(t('trade.done'), 'good');
    onchanged(r.game);
  });
  const reject = (o: TradeOffer) => run(async () => { await api(`/trades/${o.id}/reject`, { method: 'POST' }); onchanged(); });
  const cancel = async (o: TradeOffer) => {
    const ok = await askConfirm({ title: t('confirm.trade_cancel.title'), body: t('confirm.trade_cancel.body', { name: nameOf(o.to) }), confirm: t('trade.cancel') });
    if (ok) await run(async () => { await api(`/trades/${o.id}/cancel`, { method: 'POST' }); onchanged(); });
  };

  const plain = (text: string) => text.replace(CHIP_RE, (_, id: string) => sqName(id));
  const pending = $derived(offers.filter((o) => o.status === 'pending'));
  const past = $derived(offers.filter((o) => o.status !== 'pending'));
  function summary(side: TradeSide) {
    const parts = side.squares.map((id) => CHIP(id));
    if (side.cash) parts.push(ptas(side.cash));
    if (side.jail_cards) parts.push(t('ev.jail_cards', { n: side.jail_cards }));
    return parts.length ? parts.join(', ') : t('common.nothing');
  }
  /** an offer from my side: what I give and what I get */
  const mine = (o: TradeOffer) => (o.incoming ? { give: o.receive, get: o.give, other: o.from } : { give: o.give, get: o.receive, other: o.to });
  const hintsFor = (other: Participant | null | undefined, g: TradeSide, r: TradeSide) =>
    other ? tradeHints(board, st, me.engine_id, other.engine_id, g, r) : [];
  const draftHints = $derived(hintsFor(targetP, give, receive));
  const receivesMortgaged = $derived(receive.squares.some((id) => st.properties[id]?.mortgaged));
  const STATUS_ICON: Record<string, string> = { accepted: 'check', rejected: 'back', cancelled: 'back', expired: 'clock', invalid: 'alert', countered: 'swap' };
  const STEPS = [
    { n: 1, label: () => t('trade.with') },
    { n: 2, label: () => t('trade.you_give') },
    { n: 3, label: () => t('trade.you_ask') },
    { n: 4, label: () => t('trade.step_send') }
  ];
</script>

{#snippet hintList(list: TradeHint[], other: string)}
  {#each list as h (h.kind + h.group.id)}
    <p class="hint" class:good={h.kind === 'you_complete'} class:warn={h.kind !== 'you_complete'}>
      <Icon name={h.kind === 'you_complete' ? 'check' : 'alert'} />
      {t(`trade.hint.${h.kind}`, { group: loc(h.group.name), name: other })}
    </p>
  {/each}
{/snippet}

{#snippet who()}
  <div class="who" role="radiogroup" aria-label={t('trade.with')}>
    {#each others as p (p.id)}
      <button type="button" class="plain opt" role="radio" aria-checked={target === p.id} onclick={() => choose(p.id)}>
        <Piece piece={p.piece} color={p.color} size={26} />{p.name}{#if p.is_bot}<BotBadge />{/if}{#if target === p.id}<Icon name="check" />{/if}
      </button>
    {/each}
  </div>
{/snippet}

{#snippet pick(owner: Participant, side: TradeSide)}
  {@const props = tradeable(board, st, owner.engine_id)}
  {#if props.length === 0}<p class="muted small">{t('trade.no_props')}</p>{/if}
  {#each groupedSquares(board, props) as g (g.key)}
    <div class="grp">
      <span class="gname">
        {#if g.group}<i style="--c:{groupColor(board, g.group.id)}"></i>{loc(g.group.name)}{:else}<Icon name={g.kind === 'transit' ? 'train' : 'bulb'} />{t(`trade.${g.kind}`)}{/if}
      </span>
      <div class="tiles">
        {#each g.squares as sq (sq.id)}
          {@const on = side.squares.includes(sq.id)}
          <button type="button" class="plain tile" class:on aria-pressed={on} style="--c:{groupColor(board, sq.group)}" onclick={() => toggle(side, sq.id)}>
            <span class="tname">{loc(sq.name)}{#if st.properties[sq.id]?.mortgaged}<span class="mort">{t('game.mortgaged')}</span>{/if}</span>
            <span class="tprice num">{sq.price}</span>
            {#if on}<Icon name="check" />{/if}
          </button>
        {/each}
      </div>
    </div>
  {/each}
  {@render stepper(t('trade.cash'), side.cash, cashOf(owner), STEP, (v) => (side.cash = v), `cash-${owner.id}`)}
  {#if cardsOf(owner) > 0}
    {@render stepper(t('trade.jail_cards'), side.jail_cards, cardsOf(owner), 1, (v) => (side.jail_cards = v), `cards-${owner.id}`)}
  {/if}
{/snippet}

{#snippet stepper(label: string, value: number, max: number, by: number, set: (v: number) => void, id: string)}
  <div class="money">
    <label class="lbl" for={id}>{label}</label>
    <span class="st">
      <button type="button" class="plain" aria-label={t('trade.less', { n: by })} disabled={value <= 0} onclick={() => set(clamp(value - by, max))}>−</button>
      <input {id} type="number" inputmode="numeric" min="0" {max} step={by} value={value}
        onchange={(e) => set(clamp(Number((e.currentTarget as HTMLInputElement).value), max))} />
      <button type="button" class="plain" aria-label={t('trade.more', { n: by })} disabled={value >= max} onclick={() => set(clamp(value + by, max))}>+</button>
    </span>
    <span class="muted small">{by === STEP ? t('trade.of', { n: max }) : `/ ${max}`}</span>
  </div>
{/snippet}

{#snippet giveSide()}
  <section class="side">
    <h3><Icon name="next" />{t('trade.you_give')}</h3>
    {@render pick(me, give)}
  </section>
{/snippet}

{#snippet askSide()}
  {#if targetP}
    <section class="side">
      <h3><Icon name="back" />{t('trade.ask_from', { name: targetP.name })} <Piece piece={targetP.piece} color={targetP.color} size={22} /></h3>
      {@render pick(targetP, receive)}
    </section>
  {/if}
{/snippet}

{#snippet summaryBox()}
  <section class="sum">
    <h3>{t(untouched ? 'trade.suggested' : 'trade.summary')}</h3>
    {#if untouched}<p class="small muted why">{t('trade.suggested_note')}</p>{/if}
    <dl class="rows">
      <dt><Icon name="next" />{t('trade.you_give')}</dt><dd><RichText text={summary(give)} {board} /></dd>
      <dt><Icon name="back" />{t('trade.you_get')}</dt><dd><RichText text={summary(receive)} {board} /></dd>
    </dl>
    {@render hintList(draftHints, targetP?.name ?? '')}
    <label>{t('trade.note')}<input maxlength="140" bind:value={note} /></label>
    {#if receivesMortgaged}<p class="muted small">{t('trade.interest_note')}</p>{/if}
    {#if targetP?.is_bot}<p class="small muted"><Icon name="bot" /> {t('trade.bot_note', { name: targetP.name })}</p>{/if}
    {#if oneSided}<p class="small warn-line" id="one-sided"><Icon name="alert" size="1.1em" /> {t('trade.one_sided')}</p>{/if}
    <div class="row">
      <button disabled={busy || target == null || oneSided} aria-describedby={oneSided ? 'one-sided' : undefined} onclick={send}><Icon name="swap" />{targetP ? t('trade.send_to', { name: targetP.name }) : t('trade.send')}</button>
      <button class="secondary" onclick={() => (composing = false)}>{t('common.cancel')}</button>
    </div>
  </section>
{/snippet}

{#snippet noDeal()}
  {#if suggestion === 'none'}<p class="small" role="status"><Icon name="alert" size="1.1em" /> {t('trade.no_suggestion')}</p>{/if}
{/snippet}

<div class="stack trades">
  {#if !composing}
    <button class="secondary" onclick={() => start()} disabled={!others.length}><Icon name="swap" />{t('trade.new')}</button>
    {#if pending.length === 0}<p class="muted small">{t('trade.none')}</p>{/if}
    {#each pending as o (o.id)}
      {@const m = mine(o)}
      {@const other = part(m.other)}
      <article class="offer card" class:in={o.incoming}>
        <div class="ohead">
          {#if other}<Piece piece={other.piece} color={other.color} size={26} />{/if}
          <strong>{o.incoming ? t('trade.incoming', { name: nameOf(o.from) }) : t('trade.outgoing', { name: nameOf(o.to) })}</strong>
          <span class="badge2"><Icon name="clock" />{o.incoming ? t('trade.pending') : t('trade.waiting')} · {t('trade.expires', { when: formatDateTime(o.expires_at) })}</span>
        </div>
        <dl class="lanes">
          <div class="lane"><dt><Icon name="back" />{t('trade.you_get')}</dt><dd><RichText text={summary(m.get)} {board} /></dd></div>
          <div class="lane"><dt><Icon name="next" />{t('trade.you_give')}</dt><dd><RichText text={summary(m.give)} {board} /></dd></div>
        </dl>
        {@render hintList(hintsFor(other, m.give, m.get), other?.name ?? '')}
        {#if o.note}<p class="note">«{o.note}»</p>{/if}
        <div class="row">
          {#if o.incoming}
            <button class="small" disabled={busy} onclick={() => accept(o)}>{t('trade.accept')}</button>
            <button class="small secondary" disabled={busy} onclick={() => reject(o)}>{t('trade.reject')}</button>
            <button class="small secondary" disabled={busy} onclick={() => start(null, o)}>{t('trade.counter')}</button>
          {:else}
            <button class="small secondary" disabled={busy} onclick={() => cancel(o)}>{t('trade.cancel')}</button>
          {/if}
        </div>
      </article>
    {/each}
    {#if past.length}
      <h3 class="lbl">{t('trade.history')}</h3>
      <ul class="past">
        {#each past as o (o.id)}
          {@const other = part(o.incoming ? o.from : o.to)}
          <li>
            {#if other}<Piece piece={other.piece} color={other.color} size={20} />{/if}
            <span>{other?.name ?? '—'}</span>
            <span class="badge2" class:ok={o.status === 'accepted'} class:no={o.status === 'rejected'}>
              <Icon name={STATUS_ICON[o.status] ?? 'clock'} />{t(`trade.status.${o.status}`)}
            </span>
          </li>
        {/each}
      </ul>
    {/if}
  {:else if suggestion === 'loading'}
    <p class="muted" role="status">{t('trade.suggesting')}</p>
  {:else if phone}
    {@render noDeal()}
    <nav class="steps" aria-label={t('trade.steps')}>
      {#each STEPS.filter((s) => s.n >= firstStep) as s (s.n)}
        <button type="button" class="plain" class:done={s.n < step} aria-current={s.n === step ? 'step' : undefined}
          disabled={s.n > 2 && target == null} onclick={() => (step = s.n)}>{s.n - firstStep + 1}. {s.label()}</button>
      {/each}
    </nav>
    {#if step > 1 && step < 4 && targetP}
      <p class="mini">
        <Piece piece={targetP.piece} color={targetP.color} size={18} /><b>{targetP.name}</b>
        · {t('trade.you_give')}: <RichText text={summary(give)} {board} />
        {#if step === 3 || receive.squares.length}· {t('trade.you_ask')}: <RichText text={summary(receive)} {board} />{/if}
      </p>
    {/if}
    {#if step === 1}
      <h3>{t('trade.q_who')}</h3>
      {@render who()}
    {:else if step === 2}
      <h3>{t('trade.q_give')}</h3>
      {@render pick(me, give)}
    {:else if step === 3 && targetP}
      <h3>{t('trade.q_ask', { name: targetP.name })}</h3>
      {@render pick(targetP, receive)}
      {@render hintList(draftHints, targetP.name)}
    {:else}
      {@render summaryBox()}
    {/if}
    {#if step < 4}
      <div class="row nav">
        {#if step > firstStep}<button class="secondary" onclick={() => (step -= 1)}><Icon name="back" />{t('trade.back')}</button>{/if}
        {#if step === firstStep}<button class="secondary" onclick={() => (composing = false)}>{t('common.cancel')}</button>{/if}
        <button class="grow" disabled={target == null} onclick={() => (step += 1)}>{t('trade.next')}<Icon name="next" /></button>
      </div>
    {:else}
      <div class="row nav"><button class="secondary" onclick={() => (step = 3)}><Icon name="back" />{t('trade.back')}</button></div>
    {/if}
  {:else}
    {@render noDeal()}
    <!-- a suggested deal is read first and changed below -->
    {#if found}{@render summaryBox()}{/if}
    <h3 class="lbl">{t('trade.with')}</h3>
    {@render who()}
    {@render giveSide()}
    {@render askSide()}
    {#if !found}{@render summaryBox()}{/if}
  {/if}
</div>

<style>
  .trades { gap: 12px; }
  .trades :global(button svg) { width: 1.1em; height: 1.1em; }
  h3 { margin: 0; font-size: 1rem; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .lbl { font-weight: 800; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }
  .who { display: flex; gap: 8px; flex-wrap: wrap; }
  :global(:root[data-skin]) .trades .opt {
    display: inline-flex; align-items: center; gap: 6px; min-height: 44px; padding: 6px 12px 6px 6px;
    border: 1.5px solid var(--line); border-radius: var(--radius-choice); background: var(--surface); color: var(--text); font-weight: 700;
  }
  :global(:root[data-skin]) .trades .opt[aria-checked='true'] { border: 2.5px solid var(--accent); padding: 5px 11px 5px 5px; background: var(--surface-2); }
  .side { display: grid; gap: 8px; padding: 10px; border: 1px solid var(--line); border-radius: var(--radius-sm, 6px); background: var(--surface); }
  .grp { display: grid; gap: 4px; }
  .gname { display: flex; align-items: center; gap: 6px; font-size: 0.78rem; font-weight: 800; color: var(--muted); }
  .gname i { width: 10px; height: 12px; border-radius: 2px; background: var(--c); box-shadow: inset 0 0 0 1px rgb(0 0 0 / 0.3); }
  .tiles { display: flex; flex-wrap: wrap; gap: 6px; }
  :global(:root[data-skin]) .trades .tile {
    flex: 1 1 140px; display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 4px 10px 4px 12px; position: relative;
    border: 1.5px solid var(--line); border-radius: var(--radius-sm, 6px); background: var(--surface); color: var(--text);
    font-weight: 700; font-size: 0.88rem; text-align: left; overflow: hidden;
  }
  :global(:root[data-skin]) .trades .tile::before { content: ''; position: absolute; left: 0; top: 0; bottom: 0; width: 6px; background: var(--c); }
  :global(:root[data-skin]) .trades .tile.on { border: 2.5px solid var(--text); padding: 3px 9px 3px 11px; background: var(--surface-2); }
  .tname { flex: 1; min-width: 0; }
  .mort { display: block; font-weight: 400; font-size: 0.75rem; color: var(--muted); }
  .tprice { font-family: var(--f-num); font-weight: 800; color: var(--muted); }
  .money { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .money .lbl { flex: 1 1 100%; }
  .st { display: inline-flex; align-items: stretch; border: 1.5px solid var(--line); border-radius: var(--radius-sm, 6px); overflow: hidden; }
  :global(:root[data-skin]) .trades .st button { width: 44px; min-height: 44px; display: grid; place-items: center; background: var(--surface-2); color: var(--text); font-size: 1.25rem; font-weight: 800; }
  :global(:root[data-skin]) .trades .st button:disabled { opacity: 0.45; }
  .st input { width: 84px; min-height: 44px; border: 0; border-radius: 0; text-align: center; font-family: var(--f-num); font-weight: 800; background: var(--surface); color: var(--text); appearance: textfield; -moz-appearance: textfield; }
  .st input::-webkit-inner-spin-button, .st input::-webkit-outer-spin-button { -webkit-appearance: none; margin: 0; }
  .sum > .why { margin: 0; }
  .sum + .lbl { margin-top: 8px; }
  .sum { display: grid; gap: 8px; padding: 12px; border: 2px solid var(--accent); border-radius: var(--radius-sm, 6px); background: var(--surface); }
  .rows { display: grid; grid-template-columns: auto 1fr; gap: 6px 10px; margin: 0; align-items: start; }
  dt { display: flex; align-items: center; gap: 4px; font-size: 0.78rem; font-weight: 800; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); padding-top: 3px; }
  dd { margin: 0; min-width: 0; overflow-wrap: anywhere; }
  .hint { display: flex; align-items: center; gap: 6px; margin: 0; font-weight: 700; font-size: 0.88rem; }
  .hint.good { color: var(--good); }
  .hint.warn { color: var(--bad); }
  .offer { display: grid; gap: 10px; padding: 12px; }
  .offer.in { border: 2px solid var(--accent); }
  .ohead { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .badge2 { display: inline-flex; align-items: center; gap: 4px; padding: 2px 8px; border-radius: var(--radius-tag); font-size: 0.75rem; font-weight: 800;
    border: 1.5px solid var(--line); background: var(--surface-2); margin-left: auto; }
  .badge2.ok { border-color: var(--good); color: var(--good); }
  .badge2.no { border-color: var(--bad); color: var(--bad); }
  .badge2 :global(svg) { width: 1em; height: 1em; }
  .lanes { display: grid; gap: 6px; margin: 0; }
  .lane { display: grid; grid-template-columns: 6.5em 1fr; gap: 8px; align-items: start; padding: 8px; border-radius: var(--radius-sm, 6px); background: var(--surface-2); }
  .note { margin: 0; font-style: italic; color: var(--muted); }
  .past { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
  .past li { display: flex; align-items: center; gap: 8px; padding: 6px 10px; border: 1px solid var(--line); border-radius: var(--radius-sm, 6px); background: var(--surface); font-size: 0.88rem; }
  .steps { display: flex; gap: 4px; }
  :global(:root[data-skin]) .trades .steps button {
    flex: 1; display: grid; gap: 4px; min-height: 44px; padding: 0 2px; align-content: center; background: none; color: var(--muted);
    font-size: 0.75rem; font-weight: 800; text-align: center;
  }
  .steps button::before { content: ''; height: 5px; border-radius: 3px; background: var(--line); }
  .steps button.done::before, .steps button[aria-current='step']::before { background: var(--accent); }
  :global(:root[data-skin]) .trades .steps button[aria-current='step'] { color: var(--text); text-decoration: underline; text-underline-offset: 3px; }
  .mini { margin: 0; font-size: 0.85rem; padding: 8px 10px; border-radius: var(--radius-sm, 6px); background: var(--surface-2); display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }
  .nav { gap: 8px; }
  .nav .grow { flex: 1; }
  .warn-line { display: flex; gap: 6px; align-items: flex-start; font-weight: 700; margin: 0; }
</style>
