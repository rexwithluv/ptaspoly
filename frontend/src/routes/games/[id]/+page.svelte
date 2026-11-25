<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import Board from '$lib/components/Board.svelte';
  import Countdown from '$lib/components/Countdown.svelte';
  import Dice from '$lib/components/Dice.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import SquareSheet from '$lib/components/SquareSheet.svelte';
  import { describeEvent, HIGHLIGHT_KINDS } from '$lib/events';
  import { errorMessage, formatDateTime, loc, t } from '$lib/i18n/index.svelte';
  import type { Board as BoardT, Game, GameEvent } from '$lib/types';
  import Lobby from './Lobby.svelte';

  const POLL_MS = 4000;
  const id = page.params.id ?? '';
  let game = $state<Game | null>(null);
  let board = $state<BoardT | null>(null);
  let events = $state<GameEvent[]>([]);
  let error = $state<string | null>(null);
  let notFound = $state(false);
  let busy = $state(false);
  let selected = $state<number | null>(null);
  let tab = $state<'actions' | 'properties' | 'history'>('actions');

  const gs = $derived(game?.state ?? null);
  const me = $derived(game?.participants.find((p) => p.is_me) ?? null);
  const myPlayer = $derived(gs && me ? gs.players.find((p) => p.id === me.engine_id) : null);
  const current = $derived(game?.participants.find((p) => p.id === game?.current_participant_id) ?? null);
  const winner = $derived(game?.participants.find((p) => p.id === game?.winner_participant_id) ?? null);
  const allowed = $derived(new Set(game?.allowed_actions ?? []));
  const lastSeq = $derived(events.length ? events[events.length - 1].seq : 0);
  const highlight = $derived.by(() => {
    if (!board || !game) return null;
    for (let i = events.length - 1; i >= 0; i--) {
      if (HIGHLIGHT_KINDS.has(events[i].kind)) return describeEvent(events[i], board, game.participants);
    }
    return null;
  });
  const myProperties = $derived(
    board && gs && me ? board.squares.filter((s) => gs.properties[s.id]?.owner === me.engine_id) : []
  );
  const pendingSquare = $derived(board && gs?.pending_buy ? board.squares.find((s) => s.id === gs.pending_buy) : null);

  async function loadAll() {
    try {
      const g = await api<Game>(`/games/${id}`);
      board = g.board ?? board;
      game = g;
      if (g.status !== 'lobby') events = await api<GameEvent[]>(`/games/${id}/events?before=2147483647&limit=300`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) notFound = true;
      else error = errorMessage(err instanceof ApiError ? err.code : undefined);
    }
  }

  async function poll() {
    if (!game || document.visibilityState !== 'visible' || busy) return;
    try {
      const g = await api<Game | null>(`/games/${id}/gs?since=${game.version}`);
      if (!g) return;
      const wasLobby = game.status === 'lobby';
      game = { ...g, board: undefined };
      if (wasLobby && g.status !== 'lobby') await loadAll();
      else if (g.status !== 'lobby') {
        const fresh = await api<GameEvent[]>(`/games/${id}/events?after=${lastSeq}`);
        events = [...events, ...fresh];
      }
    } catch {
      /* transient: next poll will catch up */
    }
  }

  onMount(() => {
    loadAll();
    const timer = setInterval(poll, POLL_MS);
    const onVisible = () => document.visibilityState === 'visible' && poll();
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      clearInterval(timer);
      document.removeEventListener('visibilitychange', onVisible);
    };
  });

  async function act(type: string, square: string | null = null) {
    if (!game || busy) return;
    busy = true;
    error = null;
    try {
      const r = await api<{ game: Game; events: GameEvent[] }>(`/games/${id}/actions`, {
        method: 'POST',
        body: { type, square, version: game.version }
      });
      game = r.game;
      events = [...events, ...r.events];
    } catch (err) {
      const code = err instanceof ApiError ? err.code : undefined;
      error = errorMessage(code);
      if (code === 'stale_version') await loadAll();
    } finally {
      busy = false;
    }
  }

  function resign() {
    if (confirm(t('game.resign_confirm'))) act('resign');
  }

  const cashOf = (engineId: string) => gs?.players.find((p) => p.id === engineId)?.cash ?? 0;
</script>

{#if notFound}
  <div class="narrow"><div class="card">404</div></div>
{:else if !game || !board}
  <p class="center muted" style="margin-top:20vh">{t('common.loading')}</p>
{:else if game.status === 'lobby'}
  <Lobby {game} onchange={(g) => { board = g.board ?? board; game = g; if (g.status !== 'lobby') loadAll(); }} />
{:else if gs}
  <div class="layout container">
    <section class="board-col">
      <div class="row head">
        <h1>{game.name}</h1>
        <span class="badge">{t('game.round', { n: gs.round })}</span>
      </div>
      <Board {board} state={gs} participants={game.participants} onselect={(i) => (selected = i)}>
        {#snippet center()}
          <strong class="brand">Casiña</strong>
          {#if game?.status === 'finished'}
            <p class="big">{winner ? t('game.winner', { name: winner.name }) : t('game.finished')}</p>
          {:else if game?.my_turn}
            <span class="badge turn">{t('game.your_turn')}</span>
          {:else if current}
            <span class="row"><Piece piece={current.piece} color={current.color} size={20} />{t('game.turn_of', { name: current.name })}</span>
          {/if}
          <Dice roll={gs.last_roll} />
          {#if highlight}<p class="highlight">{highlight}</p>{/if}
        {/snippet}
      </Board>
    </section>

    <section class="side">
      {#if game.status === 'active'}
        <div class="card status">
          {#if game.my_turn}
            <strong>{t('game.your_turn')}</strong>
          {:else if current}
            <span>{t('game.turn_of', { name: current.name })}</span>
          {/if}
          {#if game.turn_deadline}
            <span class="muted small">{t('game.time_left', { time: '' })}<Countdown deadline={game.turn_deadline} /></span>
          {/if}
        </div>
      {/if}

      <ErrorBox message={error} />

      <div class="tabs" role="tablist">
        <button role="tab" class:active={tab === 'actions'} onclick={() => (tab = 'actions')}>{t('game.players')}</button>
        <button role="tab" class:active={tab === 'properties'} onclick={() => (tab = 'properties')}>{t('game.manage')}</button>
        <button role="tab" class:active={tab === 'history'} onclick={() => (tab = 'history')}>{t('game.history')}</button>
      </div>

      {#if game.my_turn}
        <div class="card stack actions">
          {#if gs.phase === 'in_jail'}<p class="small">{t('game.in_jail_hint')}</p>{/if}
          {#if allowed.has('roll')}
            <button class="big-btn" disabled={busy} onclick={() => act('roll')}>
              🎲 {gs.extra_roll ? t('game.roll_again') : t('game.roll')}
            </button>
          {/if}
          {#if allowed.has('pay_jail_fine')}
            <button class="secondary" disabled={busy} onclick={() => act('pay_jail_fine')}>{t('game.pay_fine', { n: gs.rules.jail_fine })}</button>
          {/if}
          {#if allowed.has('use_jail_card')}
            <button class="secondary" disabled={busy} onclick={() => act('use_jail_card')}>{t('game.use_card')}</button>
          {/if}
          {#if allowed.has('buy') && pendingSquare}
            <button class="big-btn" disabled={busy || (myPlayer?.cash ?? 0) < (pendingSquare.price ?? 0)} onclick={() => act('buy')}>
              {t('game.buy', { name: loc(pendingSquare.name), price: pendingSquare.price })}
            </button>
            <button class="secondary" disabled={busy} onclick={() => act('decline')}>{t('game.decline')}</button>
          {/if}
          {#if allowed.has('end_turn')}
            <button class="ria" disabled={busy} onclick={() => act('end_turn')}>{t('game.end_turn')} ➜</button>
          {/if}
          <p class="muted small">{t('game.auto_soon')}</p>
        </div>
      {/if}

      {#if tab === 'actions'}
        <ul class="card players">
          {#each game.participants as p (p.id)}
            {@const pl = gs.players.find((x) => x.id === p.engine_id)}
            <li class:current={p.id === game.current_participant_id} class:out={pl?.bankrupt}>
              <Piece piece={p.piece} color={p.color} size={26} />
              <span class="pname">{p.name}{p.is_me ? ' ✦' : ''}
                {#if p.status === 'dormant'}<span class="badge">{t('game.dormant')}</span>{/if}
                {#if pl?.bankrupt}<span class="badge">{p.status === 'left' ? t('game.left') : t('game.bankrupt')}</span>{/if}
                {#if pl?.in_jail}🪩{/if}
              </span>
              <span class="cash">{cashOf(p.engine_id)} pta</span>
            </li>
          {/each}
        </ul>
        {#if game.status === 'active' && myPlayer && !myPlayer.bankrupt}
          <button class="link small" onclick={resign}>{t('game.resign')}</button>
        {/if}
      {:else if tab === 'properties'}
        <div class="card stack">
          {#if myProperties.length === 0}
            <p class="muted">{t('game.no_properties')}</p>
          {:else}
            <ul class="props">
              {#each myProperties as sq (sq.id)}
                {@const prop = gs.properties[sq.id]}
                {@const color = board.groups.find((g) => g.id === sq.group)?.color}
                <li>
                  <button class="link propname" onclick={() => (selected = board!.squares.indexOf(sq))}>
                    <span class="dot" style="background:{color ?? 'var(--granite-300)'}"></span>{loc(sq.name)}
                  </button>
                  <span class="small muted">
                    {#if prop.mortgaged}{t('game.mortgaged')}{:else if prop.level}{t('game.level', { n: prop.level })}{/if}
                  </span>
                  {#if game.my_turn}
                    <span class="row">
                      {#if sq.type === 'street' && !prop.mortgaged && prop.level < 5}
                        <button class="small" disabled={busy} onclick={() => act('build', sq.id)}>＋🏠</button>
                      {/if}
                      {#if prop.level > 0}
                        <button class="small secondary" disabled={busy} onclick={() => act('sell_building', sq.id)}>－🏠</button>
                      {/if}
                      {#if !prop.mortgaged && prop.level === 0}
                        <button class="small secondary" disabled={busy} onclick={() => act('mortgage', sq.id)}>{t('game.mortgage')}</button>
                      {/if}
                      {#if prop.mortgaged}
                        <button class="small secondary" disabled={busy} onclick={() => act('unmortgage', sq.id)}>{t('game.unmortgage')}</button>
                      {/if}
                    </span>
                  {/if}
                </li>
              {/each}
            </ul>
          {/if}
        </div>
      {:else}
        <ol class="card history" reversed>
          {#each [...events].reverse() as ev (ev.seq)}
            {@const text = describeEvent(ev, board, game.participants)}
            {#if text && ev.kind !== 'can_buy'}
              <li class:turn={ev.kind === 'turn_started'} title={formatDateTime(ev.at)}>
                {text}{#if ev.auto}<span class="badge warn">{t('ev.auto')}</span>{/if}
              </li>
            {/if}
          {/each}
        </ol>
      {/if}
    </section>
  </div>

  {#if selected !== null}
    <SquareSheet {board} state={gs} participants={game.participants} index={selected} onclose={() => (selected = null)} />
  {/if}
{/if}

<style>
  .layout { display: grid; gap: 16px; }
  @media (min-width: 900px) { .layout { grid-template-columns: minmax(0, 1.4fr) minmax(300px, 1fr); align-items: start; } .side { position: sticky; top: 72px; } }
  .head { justify-content: space-between; margin-bottom: 8px; }
  .head h1 { margin: 0; font-size: 1.3rem; }
  .side { display: grid; gap: 12px; }
  .status { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .brand { font-size: 2.2em; color: var(--moss); letter-spacing: 0.5px; }
  .big { font-size: 1.3em; font-weight: 800; }
  .highlight { margin: 0; max-width: 95%; font-size: 0.95em; }
  .actions .big-btn { width: 100%; font-size: 1.1rem; min-height: 52px; }
  .tabs { display: flex; gap: 4px; background: var(--granite-100); border-radius: 999px; padding: 4px; }
  .tabs button { flex: 1; background: none; color: var(--granite-900); min-height: 36px; padding: 6px 8px; font-size: 0.9rem; }
  .tabs button.active { background: var(--surface); box-shadow: var(--shadow); }
  .players { list-style: none; margin: 0; display: grid; gap: 8px; }
  .players li { display: flex; align-items: center; gap: 8px; padding: 4px; border-radius: 10px; }
  .players li.current { background: var(--granite-50); outline: 2px solid var(--moss-light); }
  .players li.out { opacity: 0.55; }
  .pname { flex: 1; font-weight: 700; }
  .cash { font-weight: 800; font-variant-numeric: tabular-nums; }
  .props { list-style: none; padding: 0; margin: 0; display: grid; gap: 10px; }
  .props li { display: grid; gap: 4px; border-bottom: 1px solid var(--border); padding-bottom: 8px; }
  .propname { justify-content: flex-start; color: var(--text); font-weight: 700; }
  .dot { width: 12px; height: 12px; border-radius: 50%; display: inline-block; }
  .history { max-height: 60dvh; overflow: auto; margin: 0; padding-left: 28px; display: grid; gap: 4px; font-size: 0.92rem; }
  .history li.turn { margin-top: 8px; font-weight: 800; color: var(--moss); }
  .history .badge { margin-left: 6px; }
</style>
