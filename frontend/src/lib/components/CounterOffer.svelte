<script lang="ts">
  /*
   * A counter-offer: the offer received, to change it. One screen on every device: no steps and
   * nobody to choose. What changes is marked in words next to each thing and summed up in a sentence.
   */
  import { tick, untrack } from 'svelte';
  import { loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { ptas } from '$lib/money';
  import { groupColor } from '$lib/squares';
  import { changeText, isSame, sideChange, tradeable, tradeHints } from '$lib/trade';
  import type { Board, Game, Participant, TradeOffer, TradeSide } from '$lib/types';
  import { stillThere, type UnsentTrade } from '$lib/unsent';
  import BotBadge from './BotBadge.svelte';
  import Piece from './Piece.svelte';
  import RichText from './RichText.svelte';
  import TradeHints from './TradeHints.svelte';
  import TradeStepper from './TradeStepper.svelte';
  import TradeTiles from './TradeTiles.svelte';

  let { game, board, offer, busy = false, onsend, oncancel, kept = null, onkeep }: {
    game: Game; board: Board; offer: TradeOffer; busy?: boolean;
    onsend: (give: TradeSide, receive: TradeSide, note: string) => void; oncancel: () => void;
    /** how it was before going to another tab, and where to keep it */
    kept?: Extract<UnsentTrade, { kind: 'counter' }> | null; onkeep?: (now: UnsentTrade) => void;
  } = $props();

  type Kind = 'get' | 'give';
  const copy = (s: TradeSide): TradeSide => ({ ...s, squares: [...s.squares] });
  // what they give is what you get, and the other way round
  const was: Record<Kind, TradeSide> = untrack(() => ({ get: copy(offer.give), give: copy(offer.receive) }));
  let now = $state<Record<Kind, TradeSide>>({ get: copy(was.get), give: copy(was.give) });
  let adding = $state<Record<Kind, boolean>>({ get: false, give: false });
  let note = $state(untrack(() => kept?.note ?? ''));
  let addButton = $state<Record<Kind, HTMLButtonElement | null>>({ get: null, give: null });
  let closeButton = $state<Record<Kind, HTMLButtonElement | null>>({ get: null, give: null });
  let title = $state<HTMLElement | null>(null);
  $effect(() => title?.focus());

  const st = $derived(game.state!);
  const me = $derived(game.participants.find((p) => p.is_me)!);
  const them = $derived(game.participants.find((p) => p.id === offer.from)!);
  const player = (p: Participant) => st.players.find((x) => x.id === p.engine_id);
  const change = $derived({ get: sideChange(was.get, now.get), give: sideChange(was.give, now.give) });
  const same = $derived(isSame(change.get) && isSame(change.give));
  const isEmpty = (s: TradeSide) => !s.squares.length && !s.cash && !s.jail_cards;
  const oneSided = $derived(!!st.rules.two_sided_trades && (isEmpty(now.get) || isEmpty(now.give)));
  const hints = $derived(tradeHints(board, st, me.engine_id, them.engine_id, now.give, now.get));
  const mortgaged = $derived(now.get.squares.some((id) => st.properties[id]?.mortgaged));

  const has = (p: Participant) => ({ squares: tradeable(board, st, p.engine_id).map((s) => s.id), cash: player(p)?.cash ?? 0, jail_cards: player(p)?.jail_cards.length ?? 0 });
  untrack(() => { if (kept) now = { get: stillThere(kept.get, has(them)), give: stillThere(kept.give, has(me)) }; });
  $effect(() => onkeep?.({ kind: 'counter', offer: offer.id, get: now.get, give: now.give, note }));

  /** the squares of the offer stay in their place, also the ones taken out; the new ones go after */
  const rows = (k: Kind) => [...was[k].squares, ...change[k].added].map((id) => ({
    sq: board.squares.find((s) => s.id === id)!,
    tag: change[k].added.includes(id) ? 'added' : change[k].removed.includes(id) ? 'removed' : null
  }));
  /** what else could go in: nothing that was already in the offer, which has its own «Deshacer» */
  const more = (k: Kind, owner: Participant) => tradeable(board, st, owner.engine_id).filter((s) => !was[k].squares.includes(s.id));

  function toggle(k: Kind, id: string) {
    const side = now[k];
    side.squares = side.squares.includes(id) ? side.squares.filter((x) => x !== id) : [...side.squares, id];
  }
  async function press(k: Kind, id: string) {
    const added = change[k].added.includes(id);
    toggle(k, id);
    if (!added) return;
    await tick(); // its row is gone: the focus goes to where it came from
    (addButton[k] ?? closeButton[k])?.focus();
  }
  async function open(k: Kind, value: boolean) {
    adding[k] = value;
    await tick();
    (value ? closeButton[k] : addButton[k])?.focus();
  }
</script>

{#snippet side(k: Kind, owner: Participant)}
  {@const cards = player(owner)?.jail_cards.length ?? 0}
  {@const cash = player(owner)?.cash ?? 0}
  <section aria-labelledby="co-{k}">
    <h3 id="co-{k}"><Icon name={k === 'get' ? 'back' : 'next'} />{t(k === 'get' ? 'trade.you_get' : 'trade.you_give')}</h3>
    {#if rows(k).length}
      <ul>
        {#each rows(k) as { sq, tag } (sq.id)}
          {@const group = board.groups.find((g) => g.id === sq.group)}
          <li class:gone={tag === 'removed'} style="--c:{groupColor(board, sq.group)}">
            <span class="what"><b>{loc(sq.name)}</b><span class="small muted">{group ? loc(group.name) : t(`trade.${sq.type}`)} · {ptas(sq.price)}{#if st.properties[sq.id]?.mortgaged}{' · '}{t('game.mortgaged')}{/if}</span></span>
            {#if tag}<span class="tag" class:out={tag === 'removed'}><Icon name={tag === 'removed' ? 'close' : 'check'} size="1em" />{t(`trade.tag.${tag}`)}</span>{/if}
            <button type="button" class="secondary small" class:x={tag !== 'removed'} onclick={() => press(k, sq.id)}
              aria-label={tag === 'removed' ? `${t('trade.undo')}: ${loc(sq.name)}` : t('trade.remove_item', { name: loc(sq.name) })}>
              {#if tag === 'removed'}{t('trade.undo')}{:else}<Icon name="close" />{/if}
            </button>
          </li>
        {/each}
      </ul>
    {/if}
    <TradeStepper label={t('trade.cash')} value={now[k].cash} max={cash} by={10} of={t('trade.of', { n: cash })} was={was[k].cash} id="co-cash-{k}" set={(v) => (now[k].cash = v)} />
    {#if cards || was[k].jail_cards}
      <TradeStepper label={t('trade.jail_cards')} value={now[k].jail_cards} max={cards} by={1} of="/ {cards}" was={was[k].jail_cards} id="co-cards-{k}" set={(v) => (now[k].jail_cards = v)} />
    {/if}
    {#if adding[k]}
      {@const squares = more(k, owner)}
      <div class="add" role="group" aria-labelledby="co-add-{k}">
        <div class="head"><b id="co-add-{k}">{k === 'get' ? t('trade.props_theirs', { name: them.name }) : t('trade.props_mine')}</b>
          <button type="button" class="secondary small" bind:this={closeButton[k]} onclick={() => open(k, false)}>{t('common.close')}</button></div>
        {#if squares.length}<TradeTiles {board} {st} {squares} chosen={now[k].squares} ontoggle={(id) => toggle(k, id)} />
        {:else}<p class="small muted">{t('trade.no_more')}</p>{/if}
      </div>
    {:else}
      <button type="button" class="secondary addb" bind:this={addButton[k]} onclick={() => open(k, true)}><Icon name="house" />{k === 'get' ? t('trade.add_theirs', { name: them.name }) : t('trade.add_mine')}</button>
    {/if}
  </section>
{/snippet}

<div class="counter">
  <div>
    <h2 tabindex="-1" bind:this={title}><Piece piece={them.piece} color={them.color} size={30} />{t('trade.counter_to', { name: them.name })}{#if them.is_bot}<BotBadge />{/if}</h2>
    <p class="muted small">{t('trade.counter_lead')}</p>
  </div>
  <div class="sides">
    {@render side('get', them)}
    {@render side('give', me)}
  </div>
  <div class="changes" class:on={!same}>
    <h3>{t('trade.changes')}</h3>
    <div aria-live="polite" id="co-changes">
      {#if same}<p class="muted">{t('trade.no_changes')}</p>{:else}<p><RichText text={changeText(board, change.get, change.give)} {board} /></p>{/if}
    </div>
    <TradeHints {hints} other={them.name} />
  </div>
  <label>{t('trade.note')}<input maxlength="140" bind:value={note} /></label>
  {#if mortgaged}<p class="muted small">{t('trade.interest_note')}</p>{/if}
  {#if them.is_bot}<p class="small muted"><Icon name="bot" /> {t('trade.bot_note', { name: them.name })}</p>{/if}
  {#if oneSided}<p class="small one" id="co-one"><Icon name="alert" size="1.1em" /> {t('trade.one_sided')}</p>{/if}
  <p class="small muted">{t('trade.counter_replaces', { name: them.name })}</p>
  <div class="end">
    <button type="button" class="go" disabled={busy || same || oneSided} aria-describedby={oneSided ? 'co-one' : 'co-changes'} onclick={() => onsend(now.give, now.get, note)}><Icon name="swap" />{t('trade.counter_send')}</button>
    <button type="button" class="secondary" onclick={oncancel}>{t('common.cancel')}</button>
  </div>
</div>

<style>
  .counter { container-type: inline-size; display: grid; grid-template-columns: minmax(0, 1fr); gap: 14px; }
  h2, h3, p { margin: 0; }
  h2 { display: flex; align-items: center; gap: 8px; font-size: 1.25rem; outline: none; }
  h2 + p { margin-top: 4px; }
  h3 { display: flex; align-items: center; gap: 6px; font-size: 1rem; }
  label { margin: 0; }
  .sides { display: grid; grid-template-columns: minmax(0, 1fr); gap: 18px; }
  @container (min-width: 620px) { .sides { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  section { display: grid; grid-template-columns: minmax(0, 1fr); gap: 8px; align-content: start; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
  li {
    position: relative; overflow: hidden; display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 4px 8px; min-height: 52px; padding: 4px 8px 6px 16px;
    border: 1.5px solid var(--line); border-radius: var(--radius-sm); background: var(--surface);
  }
  li::before { content: ''; position: absolute; inset: 0 auto 0 0; width: 7px; background: var(--c); }
  li.gone { border-style: dashed; background: none; }
  li.gone b { text-decoration: line-through; }
  .what { flex: 1 1 110px; min-width: 0; display: grid; line-height: 1.25; overflow-wrap: anywhere; }
  .tag { display: inline-flex; align-items: center; gap: 4px; font-size: 0.8rem; font-weight: 800; white-space: nowrap; color: var(--good); }
  .tag.out { color: var(--bad); }
  li button { min-height: 40px; }
  li .x { min-width: 44px; padding: 0; display: grid; place-items: center; }
  .addb { justify-self: start; }
  .add { display: grid; gap: 10px; padding: 10px; border: 1.5px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-2); }
  .head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .changes { display: grid; gap: 6px; padding: 12px; border: 2px dashed var(--line); border-radius: var(--radius-sm); }
  .changes.on { border: 2px solid var(--accent); }
  .changes p { line-height: 1.7; }
  .one { display: flex; gap: 6px; align-items: flex-start; font-weight: 700; }
  .end { display: flex; flex-wrap: wrap; gap: 8px; }
  .end .go { flex: 1 1 auto; }
</style>
