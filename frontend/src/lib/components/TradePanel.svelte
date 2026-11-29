<script lang="ts">
  import { askConfirm } from '$lib/confirm.svelte';
  import { ptas } from '$lib/money';
  import { CHIP_RE, CHIP } from '$lib/squares';
  import RichText from './RichText.svelte';
  import { api, ApiError } from '$lib/api';
  import { errorMessage, formatDateTime, loc, t } from '$lib/i18n/index.svelte';
  import { play } from '$lib/sound';
  import { toast } from '$lib/toast.svelte';
  import type { Board, Game, TradeOffer, TradeSide } from '$lib/types';
  import Piece from './Piece.svelte';

  let { game, board, onchanged }: { game: Game; board: Board; onchanged: (g?: Game) => void } = $props();

  let offers = $state<TradeOffer[]>([]);
  let composing = $state(false);
  let counterOf = $state<string | null>(null);
  let target = $state<number | null>(null);
  let give = $state<TradeSide>({ cash: 0, squares: [], jail_cards: 0 });
  let receive = $state<TradeSide>({ cash: 0, squares: [], jail_cards: 0 });
  let note = $state('');
  let busy = $state(false);

  const st = $derived(game.state!);
  const me = $derived(game.participants.find((p) => p.is_me)!);
  const others = $derived(game.participants.filter((p) => !p.is_me && (p.status === 'active' || p.status === 'dormant')));
  const targetP = $derived(game.participants.find((p) => p.id === target) ?? null);
  const player = (engineId: string) => st.players.find((p) => p.id === engineId);
  const groupColor = (id?: string | null) => {
    const i = board.groups.findIndex((g) => g.id === id);
    return i >= 0 ? `var(--g${i + 1}, ${board.groups[i].color})` : 'var(--muted)';
  };
  /** properties that can change hands: owned and with no buildings in their colour group */
  function tradeable(engineId: string) {
    return board.squares.filter((sq) => {
      const prop = st.properties[sq.id];
      if (!prop || prop.owner !== engineId) return false;
      if (!sq.group) return true;
      return board.squares.filter((x) => x.group === sq.group).every((x) => !st.properties[x.id]?.level);
    });
  }
  const nameOf = (pid: number) => game.participants.find((p) => p.id === pid)?.name ?? '—';
  const sqName = (id: string) => loc(board.squares.find((s) => s.id === id)?.name);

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
    target = counter ? counter.from : (to ?? others[0]?.id ?? null);
    // a counter-offer starts from the mirror of the offer received
    give = counter ? { ...counter.receive, squares: [...counter.receive.squares] } : { cash: 0, squares: [], jail_cards: 0 };
    receive = counter ? { ...counter.give, squares: [...counter.give.squares] } : { cash: 0, squares: [], jail_cards: 0 };
    note = '';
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
  const send = () => run(async () => {
    await api(`/games/${game.id}/trades`, { method: 'POST', body: { to: target, give, receive, note: note || null, counter_of: counterOf } });
    composing = false;
    toast(t('trade.sent'), 'good');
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
</script>

<div class="stack">
  {#if !composing}
    <button class="secondary" onclick={() => start()} disabled={!others.length}>＋ {t('trade.new')}</button>
    {#if pending.length === 0}<p class="muted small">{t('trade.none')}</p>{/if}
    {#each pending as o (o.id)}
      <div class="offer card">
        <div class="spread">
          <strong>{o.incoming ? t('trade.incoming', { name: nameOf(o.from) }) : t('trade.outgoing', { name: nameOf(o.to) })}</strong>
          <span class="muted small">{t('trade.expires', { when: formatDateTime(o.expires_at) })}</span>
        </div>
        <div class="swap">
          <div><small class="muted">{o.incoming ? t('trade.you_get') : t('trade.you_give')}</small><span><RichText text={summary(o.give)} {board} /></span></div>
          <span aria-hidden="true">⇄</span>
          <div><small class="muted">{o.incoming ? t('trade.you_give') : t('trade.you_get')}</small><span><RichText text={summary(o.receive)} {board} /></span></div>
        </div>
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
      </div>
    {/each}
    {#if past.length}
      <details>
        <summary class="muted small">{t('trade.history')}</summary>
        <ul class="past">
          {#each past as o (o.id)}
            <li class="small">{o.incoming ? nameOf(o.from) : nameOf(o.to)} · {t(`trade.status.${o.status}`)}</li>
          {/each}
        </ul>
      </details>
    {/if}
  {:else}
    <label>{t('trade.with')}
      <select bind:value={target}>
        {#each others as p (p.id)}<option value={p.id}>{p.name}</option>{/each}
      </select>
    </label>
    <div class="cols">
      {#each [{ title: t('trade.you_give'), side: give, owner: me }, { title: t('trade.you_get'), side: receive, owner: targetP }] as col (col.title)}
        <fieldset>
          <legend class="row">{#if col.owner}<Piece piece={col.owner.piece} color={col.owner.color} size={20} />{/if}{col.title}</legend>
          {#if col.owner}
            {@const props = tradeable(col.owner.engine_id)}
            {#if props.length === 0}<p class="muted small">{t('trade.no_props')}</p>{/if}
            {#each props as sq (sq.id)}
              <label class="pick">
                <input type="checkbox" checked={col.side.squares.includes(sq.id)} onchange={() => toggle(col.side, sq.id)} />
                <i style="background: {groupColor(sq.group)}"></i>{loc(sq.name)}{#if st.properties[sq.id]?.mortgaged} · <span class="muted">{t('game.mortgaged')}</span>{/if}
              </label>
            {/each}
            <label class="small">{t('trade.cash')}
              <input type="number" min="0" max={player(col.owner.engine_id)?.cash ?? 0} step="10" bind:value={col.side.cash} />
            </label>
            {#if (player(col.owner.engine_id)?.jail_cards.length ?? 0) > 0}
              <label class="small">{t('trade.jail_cards')}
                <input type="number" min="0" max={player(col.owner.engine_id)?.jail_cards.length} bind:value={col.side.jail_cards} />
              </label>
            {/if}
          {/if}
        </fieldset>
      {/each}
    </div>
    <label>{t('trade.note')}<input maxlength="140" bind:value={note} /></label>
    <p class="muted small">{t('trade.interest_note')}</p>
    <div class="row">
      <button disabled={busy || target == null} onclick={send}>{t('trade.send')}</button>
      <button class="secondary" onclick={() => (composing = false)}>{t('common.cancel')}</button>
    </div>
  {/if}
</div>

<style>
  .offer { display: grid; gap: 8px; padding: 12px; }
  .swap { display: grid; grid-template-columns: 1fr auto 1fr; gap: 8px; align-items: center; }
  .swap div { display: grid; gap: 2px; background: var(--surface-2); border-radius: var(--radius-sm); padding: 8px; min-width: 0; overflow-wrap: anywhere; }
  .note { margin: 0; font-style: italic; color: var(--muted); }
  .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  @media (max-width: 520px) { .cols { grid-template-columns: 1fr; } }
  fieldset { border: 1px solid var(--line); border-radius: var(--radius-sm); padding: 8px; margin: 0; display: grid; gap: 6px; min-width: 0; }
  legend { font-weight: 800; padding: 0 4px; gap: 6px; }
  .pick { display: flex; align-items: center; gap: 6px; font-weight: 600; font-size: 0.9rem; }
  .pick i { width: 10px; height: 10px; border-radius: 2px; flex-shrink: 0; }
  .past { margin: 6px 0 0; padding-left: 18px; }
</style>
