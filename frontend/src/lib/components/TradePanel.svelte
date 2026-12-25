<script lang="ts">
  /*
   * Trades (#183). Proposing one: on a phone, in steps (who, what you give, what you ask, send);
   * on a computer, the whole table at once. The same pieces and the same state in both.
   * Answering one with another is its own screen (CounterOffer).
   * Offers: a card each, with what you get and give, what it does to the colour groups and a status
   * that says it in words and with an icon, never by colour alone.
   */
  import { onMount, untrack } from 'svelte';
  import { askConfirm } from '$lib/confirm.svelte';
  import { ptas } from '$lib/money';
  import { CHIP, CHIP_RE } from '$lib/squares';
  import { chips, sideChange, sideText, tradeable, tradeHints } from '$lib/trade';
  import RichText from './RichText.svelte';
  import { api, ApiError } from '$lib/api';
  import { errorMessage, formatDateTime, loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { play } from '$lib/sound';
  import { toast } from '$lib/toast.svelte';
  import type { Board, Game, Participant, TradeOffer, TradeSide } from '$lib/types';
  import { keepUnsent, stillThere, unsent, type UnsentTrade } from '$lib/unsent';
  import Piece from './Piece.svelte';
  import BotBadge from './BotBadge.svelte';
  import CounterOffer from './CounterOffer.svelte';
  import TradeHints from './TradeHints.svelte';
  import TradeStepper from './TradeStepper.svelte';
  import TradeTiles from './TradeTiles.svelte';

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
  /** the offer being answered with another one */
  let answering = $state<TradeOffer | null>(null);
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
    const list = await api<TradeOffer[]>(`/games/${game.id}/trades`).catch(() => null);
    if (!list) return;
    offers = list;
    // a counter-offer half made, before going to another tab
    if (kept?.kind !== 'counter' || answering || composing) return;
    answering = list.find((o) => o.id === (kept as { offer: string }).offer && o.status === 'pending') ?? null;
    if (!answering) { kept = null; toast(t('err.offer_closed'), 'info'); }
  }

  /* What you are making is still there after a look at the board: this panel goes away with its tab */
  const gid = untrack(() => game.id);
  let kept = $state.raw<UnsentTrade | null>(unsent('trade', gid));
  const has = (p: Participant | null | undefined) => ({ squares: p ? tradeable(board, st, p.engine_id).map((s) => s.id) : [], cash: cashOf(p ?? null), jail_cards: cardsOf(p ?? null) });
  untrack(() => {
    if (kept?.kind !== 'new') return;
    const { target: to, note: words, step: at, ...sides } = kept;
    composing = true;
    target = others.some((p) => p.id === to) ? to : null;
    give = stillThere(sides.give, has(me));
    receive = stillThere(sides.receive, has(targetP));
    note = words;
    step = target == null ? firstStep : at;
  });
  $effect(() => {
    if (composing) keepUnsent('trade', gid, { kind: 'new', target, give, receive, note, step });
    else if (!answering && kept?.kind !== 'counter') keepUnsent('trade', gid, null);
  });
  /** no longer answering: sent, cancelled or closed by the other person */
  function stopAnswering() { answering = null; kept = null; }
  $effect(() => {
    void game.activity;
    load();
  });

  function start(to: number | null = null) {
    composing = true;
    stopAnswering();
    target = to ?? (others.length === 1 ? others[0].id : null);
    give = empty();
    receive = empty();
    note = '';
    suggestion = null;
    step = target == null ? 1 : 2;
  }
  // whoever made it took it back, or its time ran out, while you were changing it
  $effect(() => {
    if (!answering || busy || offers.some((o) => o.id === answering!.id && o.status === 'pending')) return;
    stopAnswering();
    toast(t('err.offer_closed'), 'info');
  });
  $effect(() => {
    if (!propose) return;
    const { to, square } = propose;
    untrack(() => {
      // already making a trade with them: one more thing to ask for
      if (composing && target === to && suggestion !== 'loading') {
        if (!receive.squares.includes(square)) receive.squares = [...receive.squares, square];
        step = 3;
        onproposed?.();
        return;
      }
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
  const send = (body: { to: number | null; give: TradeSide; receive: TradeSide; note: string; counter_of?: string }) => run(async () => {
    const sent = await api<TradeOffer>(`/games/${game.id}/trades`, { method: 'POST', body: { ...body, note: body.note || null } });
    composing = false;
    stopAnswering();
    // a bot (#250) answers at once: yes, no, or the same trade for another sum
    if (sent.status === 'accepted') toast(t('trade.done'), 'good');
    else if (sent.status === 'countered') toast(t('trade.bot_countered', { name: nameOf(sent.to) }), 'info', 6000);
    else if (sent.status === 'rejected') toast(t('trade.bot_rejected', { name: nameOf(sent.to) }), 'info', 6000);
    else toast(t(body.counter_of ? 'trade.counter_sent' : 'trade.sent'), 'good');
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
  const mine = (o: TradeOffer) => (o.incoming ? { give: o.receive, get: o.give, other: o.from, was: o.answers && { give: o.answers.receive, get: o.answers.give } } : { give: o.give, get: o.receive, other: o.to, was: o.answers && { give: o.answers.give, get: o.answers.receive } });
  const hintsFor = (other: Participant | null | undefined, g: TradeSide, r: TradeSide) =>
    other ? tradeHints(board, st, me.engine_id, other.engine_id, g, r) : [];
  const draftHints = $derived(hintsFor(targetP, give, receive));
  const receivesMortgaged = $derived(receive.squares.some((id) => st.properties[id]?.mortgaged));
  type Line = { key: string; text: string; tag: string };
  /** one side of an offer, a thing per line; in a counter-offer, with what changes from the offer it answers */
  function lines(now: TradeSide, was: TradeSide | null | undefined): Line[] {
    const c = was ? sideChange(was, now) : null;
    const out: Line[] = now.squares.map((id) => ({ key: id, text: CHIP(id), tag: c?.added.includes(id) ? t('trade.tag.new') : '' }));
    // «en vez de» goes with the last new one; with nothing new in its place, a line of its own
    const last = out.findLast((l) => l.tag);
    if (c?.removed.length && last) last.tag = t('trade.tag.instead', { list: names(c.removed) });
    else if (c?.removed.length) out.push({ key: 'gone', text: '', tag: t('trade.tag.without', { list: names(c.removed) }) });
    if (now.cash || c?.cash) out.push({ key: 'cash', text: ptas(now.cash), tag: c?.cash ? t('trade.was', { n: was!.cash }) : '' });
    if (now.jail_cards || c?.jail_cards) out.push({ key: 'cards', text: t('ev.jail_cards', { n: now.jail_cards }), tag: c?.jail_cards ? t('trade.was', { n: was!.jail_cards }) : '' });
    return out.length ? out : [{ key: 'none', text: t('common.nothing'), tag: '' }];
  }
  const names = (ids: string[]) => plain(chips(board, ids));
  const STATUS_ICON: Record<string, string> = { accepted: 'check', rejected: 'back', cancelled: 'back', expired: 'clock', invalid: 'alert', countered: 'swap' };
  const STEPS = [
    { n: 1, label: () => t('trade.with') },
    { n: 2, label: () => t('trade.you_give') },
    { n: 3, label: () => t('trade.you_ask') },
    { n: 4, label: () => t('trade.step_send') }
  ];
</script>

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
  <TradeTiles {board} {st} squares={props} chosen={side.squares} ontoggle={(id) => toggle(side, id)} />
  <TradeStepper label={t('trade.cash')} value={side.cash} max={cashOf(owner)} by={STEP} of={t('trade.of', { n: cashOf(owner) })} id="cash-{owner.id}" set={(v) => (side.cash = v)} />
  {#if cardsOf(owner) > 0}
    <TradeStepper label={t('trade.jail_cards')} value={side.jail_cards} max={cardsOf(owner)} by={1} of="/ {cardsOf(owner)}" id="cards-{owner.id}" set={(v) => (side.jail_cards = v)} />
  {/if}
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
    <TradeHints hints={draftHints} other={targetP?.name ?? ''} />
    <label>{t('trade.note')}<input maxlength="140" bind:value={note} /></label>
    {#if receivesMortgaged}<p class="muted small">{t('trade.interest_note')}</p>{/if}
    {#if targetP?.is_bot}<p class="small muted"><Icon name="bot" /> {t('trade.bot_note', { name: targetP.name })}</p>{/if}
    {#if oneSided}<p class="small warn-line" id="one-sided"><Icon name="alert" size="1.1em" /> {t('trade.one_sided')}</p>{/if}
    <div class="row">
      <button disabled={busy || target == null || oneSided} aria-describedby={oneSided ? 'one-sided' : undefined} onclick={() => send({ to: target, give, receive, note })}><Icon name="swap" />{targetP ? t('trade.send_to', { name: targetP.name }) : t('trade.send')}</button>
      <button class="secondary" onclick={() => (composing = false)}>{t('common.cancel')}</button>
    </div>
  </section>
{/snippet}

{#snippet noDeal()}
  {#if suggestion === 'none'}<p class="small" role="status"><Icon name="alert" size="1.1em" /> {t('trade.no_suggestion')}</p>{/if}
{/snippet}

{#snippet lane(label: string, icon: string, list: Line[])}
  <div class="lane"><dt><Icon name={icon} />{label}</dt>
    <dd>{#each list as l (l.key)}<span class="line">{#if l.text}<span><RichText text={l.text} {board} /></span>{/if}{#if l.tag}<em>{l.tag}</em>{/if}</span>{/each}</dd></div>
{/snippet}

<div class="stack trades">
  {#if answering}
    {@const o = answering}
    {#key o.id}<CounterOffer {game} {board} offer={o} {busy} oncancel={stopAnswering}
      kept={kept?.kind === 'counter' && kept.offer === o.id ? kept : null} onkeep={(k) => keepUnsent('trade', gid, k)}
      onsend={(give, receive, note) => send({ to: o.from, give, receive, note, counter_of: o.id })} />{/key}
  {:else if !composing}
    <button class="secondary" onclick={() => start()} disabled={!others.length}><Icon name="swap" />{t('trade.new')}</button>
    {#if pending.length === 0}<p class="muted small">{t('trade.none')}</p>{/if}
    {#each pending as o (o.id)}
      {@const m = mine(o)}
      {@const other = part(m.other)}
      <article class="offer card" class:in={o.incoming}>
        <div class="ohead">
          {#if other}<Piece piece={other.piece} color={other.color} size={26} />{/if}
          <strong>{t(`trade.${o.incoming ? 'incoming' : 'outgoing'}${m.was ? '_counter' : ''}`, { name: nameOf(m.other) })}</strong>
          <span class="badge2"><Icon name="clock" />{o.incoming ? t('trade.pending') : t('trade.waiting')} · {t('trade.expires', { when: formatDateTime(o.expires_at) })}</span>
        </div>
        <dl class="lanes">
          {@render lane(t('trade.you_get'), 'back', lines(m.get, m.was?.get))}
          {@render lane(t('trade.you_give'), 'next', lines(m.give, m.was?.give))}
        </dl>
        <TradeHints hints={hintsFor(other, m.give, m.get)} other={other?.name ?? ''} />
        {#if o.note}<p class="note">«{o.note}»</p>{/if}
        {#if o.incoming && m.was}<p class="small muted replaced">{t('trade.counter_replaced')}</p>{/if}
        <div class="row">
          {#if o.incoming}
            <button class="small" disabled={busy} onclick={() => accept(o)}>{t('trade.accept')}</button>
            <button class="small secondary" disabled={busy} onclick={() => reject(o)}>{t('trade.reject')}</button>
            <button class="small secondary" disabled={busy} onclick={() => (answering = o)}>{t('trade.counter')}</button>
          {:else}
            <button class="small secondary" disabled={busy} onclick={() => cancel(o)}>{t('trade.cancel')}</button>
          {/if}
        </div>
      </article>
    {/each}
    {#if past.length}
      <h3 class="lbl before">{t('trade.history')}</h3>
      <ul class="past">
        {#each past as o (o.id)}
          {@const m = mine(o)}
          {@const other = part(m.other)}
          {@const done = o.status === 'accepted'}
          <li>
            <div class="ohead">
              {#if other}<Piece piece={other.piece} color={other.color} size={24} />{/if}
              <strong>{other?.name ?? '—'}</strong>
              <span class="badge2" class:ok={done} class:no={o.status === 'rejected'}>
                <Icon name={STATUS_ICON[o.status] ?? 'clock'} />{t(`trade.status.${o.status}`)}
              </span>
            </div>
            <p><RichText text={t(done ? 'trade.past.got' : 'trade.past.get', { list: sideText(board, m.get) })} {board} /></p>
            <p><RichText text={t(done ? 'trade.past.gave' : 'trade.past.give', { list: sideText(board, m.give) })} {board} /></p>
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
      <TradeHints hints={draftHints} other={targetP.name} />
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
  .sum > .why { margin: 0; }
  .sum + .lbl { margin-top: 8px; }
  .sum { display: grid; gap: 8px; padding: 12px; border: 2px solid var(--accent); border-radius: var(--radius-sm, 6px); background: var(--surface); }
  .rows { display: grid; grid-template-columns: auto 1fr; gap: 6px 10px; margin: 0; align-items: start; }
  dt { display: flex; align-items: center; gap: 4px; font-size: 0.78rem; font-weight: 800; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); padding-top: 3px; }
  dd { margin: 0; min-width: 0; overflow-wrap: anywhere; }
  .offer { display: grid; gap: 10px; padding: 12px; }
  .offer.in { border: 2px solid var(--accent); }
  .ohead { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .badge2 { display: inline-flex; align-items: center; gap: 4px; padding: 2px 8px; border-radius: var(--radius-tag); font-size: 0.75rem; font-weight: 800;
    border: 1.5px solid var(--line); background: var(--surface-2); margin-left: auto; }
  .badge2.ok { border-color: var(--good); color: var(--good); }
  .badge2.no { border-color: var(--bad); color: var(--bad); }
  .badge2 :global(svg) { width: 1em; height: 1em; }
  .lanes { display: grid; gap: 6px; margin: 0; }
  .lane { display: grid; grid-template-columns: 5.6em minmax(0, 1fr); gap: 8px; align-items: start; padding: 8px; border-radius: var(--radius-sm, 6px); background: var(--surface-2); }
  @media (max-width: 420px) { .lane { grid-template-columns: minmax(0, 1fr); gap: 4px; } }
  .lane dd { display: grid; gap: 6px; }
  .line { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 8px; }
  .line em { font-style: normal; font-size: 0.82rem; font-weight: 800; color: var(--good); }
  .replaced, .past p { margin: 0; }
  .past p { line-height: 1.6; }
  .note { margin: 0; font-style: italic; color: var(--muted); }
  .trades > .before { margin-top: 12px; }
  .past { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
  .past li { display: grid; gap: 4px; padding: 8px 10px; border: 1px solid var(--line); border-radius: var(--radius-sm, 6px); background: var(--surface); font-size: 0.88rem; }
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
