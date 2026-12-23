<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { api, ApiError } from '$lib/api';
  import { APP_NAME } from '$lib/brand';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import { errorMessage, loc, t } from '$lib/i18n/index.svelte';

  /* «Find a game» (#34): open rooms waiting for people. No matchmaking: you pick one and join. */
  type Room = {
    id: string; name: string; board_id: string; board_name: Record<string, string> | null; board_colors: string[];
    turn_timeout_minutes: number; max_players: number; max_rounds: number | null; creator: string | null;
    locale: 'es' | 'gl' | null; rules: string[]; created_at: string;
    players: { name: string; piece: string; color: string; bot?: boolean }[];
  };
  let rooms = $state<Room[] | null>(null);
  let more = $state(false);
  let joined = $state(0);
  let maxJoined = $state(5);
  let busy = $state<string | null>(null);
  let error = $state<string | null>(null);

  async function load(append = false) {
    try {
      const r = await api<{ games: Room[]; more: boolean; joined: number; max_joined: number }>(
        `/games/public?offset=${append && rooms ? rooms.length : 0}`);
      rooms = append && rooms ? [...rooms, ...r.games] : r.games;
      more = r.more;
      joined = r.joined;
      maxJoined = r.max_joined;
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
      rooms ??= [];
    }
  }
  onMount(() => load());

  async function join(room: Room) {
    busy = room.id;
    error = null;
    try {
      await api(`/games/${room.id}/join`, { method: 'POST', body: {} });
      goto(`${base}/games/${room.id}`);
    } catch (err) {
      const code = err instanceof ApiError ? err.code : undefined;
      error = code === 'too_many_public_rooms' ? t('public.too_many', { n: maxJoined }) : errorMessage(code);
      busy = null;
      if (code === 'game_full' || code === 'game_already_started') load();
    }
  }

  /* filters (PC layout): by board and «with seats», on the rooms already loaded */
  let boardFilter = $state<string | null>(null);
  let freeOnly = $state(false);
  const boards = $derived.by(() => {
    const seen = new Map<string, Record<string, string>>();
    for (const r of rooms ?? []) if (r.board_name && !seen.has(r.board_id)) seen.set(r.board_id, r.board_name);
    return [...seen].map(([id, name]) => ({ id, name }));
  });
  const shown = $derived(
    (rooms ?? []).filter((r) => (!boardFilter || r.board_id === boardFilter) && (!freeOnly || r.players.length < r.max_players))
  );
  const clearFilters = () => { boardFilter = null; freeOnly = false; };

  const thumb = (r: Room) => {
    const c = r.board_colors.filter(Boolean);
    const pick = [c[0], c[2] ?? c[1], c[4] ?? c[0], c[6] ?? c[3]].map((x) => x ?? 'var(--line)');
    return `conic-gradient(${pick[0]} 0 25%, ${pick[1]} 0 50%, ${pick[2]} 0 75%, ${pick[3]} 0)`;
  };
  const turn = (m: number) => (m < 1440 ? t('public.turn_hours', { n: m / 60 }) : t('public.turn_days', { n: m / 1440 }));
  const ruleText = (r: Room, key: string) => (key === 'max_rounds' ? t('public.rule.max_rounds', { n: r.max_rounds }) : t(`public.rule.${key}`));
</script>

<svelte:head><title>{t('public.title')} · {APP_NAME}</title></svelte:head>

<div class="container stack">
  <h1>{t('public.title')}</h1>
  <p class="muted intro">{t('public.intro')}</p>
  <ErrorBox message={error} />
  {#if joined >= maxJoined}<p class="notice">{t('public.too_many', { n: maxJoined })}</p>{/if}
  {#if rooms === null}
    <p class="muted">{t('common.loading')}</p>
  {:else if rooms.length === 0}
    <div class="card stack">
      <p>{t('public.none')}</p>
      <a class="btn secondary" href="{base}/games/new">{t('public.create')}</a>
    </div>
  {:else}
    <div class="filters" role="group" aria-label={t('public.filters')}>
      <button class="chip" class:on={!boardFilter} class:ticked={!boardFilter} aria-pressed={!boardFilter}
        onclick={() => (boardFilter = null)}>{t('public.filter_all')}</button>
      {#each boards as b (b.id)}
        <button class="chip" class:on={boardFilter === b.id} class:ticked={boardFilter === b.id} aria-pressed={boardFilter === b.id}
          onclick={() => (boardFilter = boardFilter === b.id ? null : b.id)}>{loc(b.name)}</button>
      {/each}
      <button class="chip" class:on={freeOnly} class:ticked={freeOnly} aria-pressed={freeOnly}
        onclick={() => (freeOnly = !freeOnly)}>{t('public.filter_free')}</button>
    </div>
    {#if shown.length === 0}
      <div class="card stack">
        <p>{t('public.none_filtered')}</p>
        <button class="secondary" onclick={clearFilters}>{t('public.clear_filters')}</button>
      </div>
    {/if}
    <ul class="rooms">
      {#each shown as r (r.id)}
        {@const free = r.max_players - r.players.length}
        <li class="card room">
          <div class="top">
            <span class="thumb" aria-hidden="true" style="background: {thumb(r)}"><span></span></span>
            <div class="info">
              <h2>{r.name}</h2>
              <p class="meta muted small">
                {#if r.board_name}<a href="{base}/boards/{r.board_id}">{loc(r.board_name)}</a>{/if}
                <span>{turn(r.turn_timeout_minutes)}</span>
                {#if r.locale}<span>{t(`lang.${r.locale}`)}</span>{/if}
              </p>
              <p class="seats" aria-hidden="true">
                {#each r.players as p, i (i)}<Piece piece={p.piece} color={p.color} size={22} />{/each}
                {#each Array(free) as _, i (i)}<span class="seat-free" aria-hidden="true"></span>{/each}
              </p>
              <p class="small">
                {t('public.seats', { n: r.players.length, max: r.max_players })} · {r.players.map((p) => (p.bot ? `${p.name} (${t('bot.badge')})` : p.name)).join(', ')}
              </p>
              <p class="small muted">{r.rules.length ? r.rules.map((k) => ruleText(r, k)).join(' · ') : t('public.rule.classic')}</p>
            </div>
          </div>
          <button onclick={() => join(r)} disabled={busy !== null || joined >= maxJoined}
            aria-label={t('public.join_named', { name: r.name })}>{t('public.join')}</button>
        </li>
      {/each}
    </ul>
    {#if more}<button class="secondary" onclick={() => load(true)}>{t('public.more')}</button>{/if}
  {/if}
  <a class="btn secondary" href="{base}/games"><Icon name="back" />{t('common.back')}</a>
</div>

<style>
  .intro { max-width: 60ch; }
  /* three rooms a row on a computer, one on a phone (PC layout) */
  .rooms {
    list-style: none; margin: 0; padding: 0; display: grid; gap: 12px;
    grid-template-columns: repeat(auto-fill, minmax(min(320px, 100%), 1fr)); align-items: stretch;
  }
  .room { display: grid; gap: 12px; grid-template-rows: 1fr auto; min-width: 0; }
  .filters { display: flex; flex-wrap: wrap; gap: 6px; }
  /* pills in every theme, as in the games list (the themes style buttons with a stronger selector) */
  :global(:root[data-skin]) .filters button.chip.chip {
    min-height: 40px; padding: 6px 14px; background: var(--surface); color: var(--text);
    border: 1.5px solid var(--text); box-shadow: none; font-size: 0.85rem; border-radius: var(--radius-choice);
  }
  :global(:root[data-skin]) .filters button.chip.chip.on { background: var(--text); color: var(--bg); border-color: var(--text); }
  .top { display: grid; grid-template-columns: 48px minmax(0, 1fr); gap: 12px; align-items: start; }
  .info { display: grid; gap: 4px; min-width: 0; }
  .info h2 { margin: 0; font-size: 1.1rem; overflow-wrap: anywhere; }
  .info p { margin: 0; }
  .meta { display: flex; flex-wrap: wrap; gap: 2px 12px; }
  .seats { display: flex; flex-wrap: wrap; gap: 4px; align-items: center; }
  .seat-free { width: 22px; height: 22px; border-radius: 50%; border: 2px dashed var(--muted); box-sizing: border-box; }
  .thumb {
    width: 48px; height: 48px; border: 3px solid var(--board-frame, var(--text)); border-radius: var(--board-radius, 4px);
    position: relative; box-sizing: border-box;
  }
  .thumb span { position: absolute; inset: 8px; background: var(--center-bg, var(--surface-2)); }
</style>
