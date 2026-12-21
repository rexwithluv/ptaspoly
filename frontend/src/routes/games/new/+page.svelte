<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import BoardPreview from '$lib/components/BoardPreview.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import { errorMessage, loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';

  type BoardOption = {
    id: string; name: Record<string, string>; default: boolean; size: number; price_min: number; price_max: number;
    groups: { id: string; color: string; name: Record<string, string> }[];
    squares: { type: string; group: string | null; name: Record<string, string> }[];
  };
  let boards = $state<BoardOption[]>([]);
  let name = $state('');
  let boardId = $state('default');
  let timeout = $state(1440);
  let maxRounds = $state<number | null>(null);
  let cash = $state(1500);
  let auctions = $state(true);
  let offTurn = $state(true);
  let streetlights = $state(false);
  let isPublic = $state(false);
  let error = $state<string | null>(null);
  let busy = $state(false);
  const TIMEOUTS = [60, 240, 720, 1440, 2880, 4320];

  onMount(async () => {
    boards = await api<BoardOption[]>('/boards');
    // «Crear partida con este tablero» from «Tableros» arrives with ?board=
    const asked = page.url.searchParams.get('board');
    boardId = boards.find((b) => b.id === asked)?.id ?? boards.find((b) => b.default)?.id ?? boards[0]?.id ?? 'default';
  });
  const streets = (b: BoardOption) => b.squares.filter((s) => s.group).map((s) => loc(s.name));

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    busy = true;
    error = null;
    try {
      const g = await api('/games', {
        method: 'POST',
        body: {
          name, board_id: boardId, public: isPublic,
          settings: {
            turn_timeout_minutes: timeout,
            rules: {
              starting_cash: cash, max_rounds: maxRounds || null, auction_mode: auctions ? 'sealed' : 'off',
              off_turn_management: offTurn, manual_debts: offTurn, streetlights
            }
          }
        }
      });
      goto(`${base}/games/${g.id}`);
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
    } finally {
      busy = false;
    }
  }
  const label = (m: number) => (m < 1440 ? t('new.hours', { n: m / 60 }) : t('new.days', { n: m / 1440 }));
</script>

<div class="narrow stack">
  <h1>{t('new.title')}</h1>
  <form class="card stack" onsubmit={submit}>
    <ErrorBox message={error} />
    <label>{t('new.name')}<input required maxlength="60" placeholder={t('new.name_placeholder')} bind:value={name} /></label>
    <fieldset class="boards">
      <legend>{t('new.board')}</legend>
      {#each boards as b (b.id)}
        <label class="board-option" class:on={boardId === b.id}>
          <input type="radio" name="board" value={b.id} bind:group={boardId} />
          <span class="preview"><BoardPreview squares={b.squares} groups={b.groups} /></span>
          <span class="info">
            <strong>{loc(b.name)}</strong>
            <span class="muted small">{t('new.board_info', { n: b.size, min: b.price_min, max: b.price_max })}</span>
            <span class="muted small sample">{streets(b).slice(0, 4).join(' · ')}…</span>
          </span>
        </label>
      {/each}
      {#if boards.length}
        {@const chosen = boards.find((b) => b.id === boardId)}
        <a class="see small" href="{base}/boards/{boardId}">{chosen ? t('boards.see_named', { name: loc(chosen.name) }) : t('boards.see')}</a>
      {/if}
    </fieldset>
    <label>{t('new.timeout')}<select bind:value={timeout}>{#each TIMEOUTS as m}<option value={m}>{label(m)}</option>{/each}</select></label>
    <label>{t('new.starting_cash')}<input type="number" min="500" max="10000" step="100" bind:value={cash} /></label>
    <label>{t('new.max_rounds')}
      <select bind:value={maxRounds}>
        <option value={null}>{t('new.no_limit')}</option>
        {#each [10, 15, 20, 30, 50] as n}<option value={n}>{n}</option>{/each}
      </select>
      <span class="muted small">{t('new.max_rounds_hint')}</span>
    </label>
    <label class="check"><input type="checkbox" bind:checked={auctions} /> {t('new.auctions')}</label>
    <label class="check"><input type="checkbox" bind:checked={offTurn} /> {t('new.off_turn')}</label>
    <label class="check streetlights"><input type="checkbox" bind:checked={streetlights} aria-describedby="streetlights-help" />
      <span><Icon name="night" /> {t('new.streetlights')}<span class="small muted block" id="streetlights-help">{t('new.streetlights_help')}</span></span></label>
    <fieldset class="who">
      <legend>{t('new.who')}</legend>
      <label class="opt" class:on={!isPublic}><input type="radio" name="who" value={false} bind:group={isPublic} />
        <span><strong>{t('new.who_link')}</strong><span class="small muted block">{t('new.who_link_help')}</span></span></label>
      <label class="opt" class:on={isPublic}><input type="radio" name="who" value={true} bind:group={isPublic} />
        <span><strong>{t('new.who_anyone')}</strong><span class="small muted block">{t('new.who_anyone_help')}</span></span></label>
    </fieldset>
    <button type="submit" disabled={busy}>{t('new.create')}</button>
  </form>
</div>

<style>
  .streetlights .block, .opt .block { display: block; font-weight: 400; margin-top: 2px; }
  .who { border: none; padding: 0; margin: 0; display: grid; gap: 8px; }
  .who legend { font-weight: 700; font-size: 0.9rem; margin-bottom: 6px; padding: 0; }
  .opt { display: flex; gap: 10px; align-items: flex-start; padding: 10px; border: 1.5px solid var(--control); border-radius: var(--radius-sm); font-weight: 400; cursor: pointer; }
  .opt.on { border-color: var(--focus); box-shadow: 0 0 0 2px var(--focus); }
  .opt input { margin-top: 3px; }
  .boards { border: none; padding: 0; margin: 0; display: grid; gap: 8px; }
  .boards legend { font-weight: 700; font-size: 0.9rem; margin-bottom: 6px; padding: 0; }
  .board-option {
    display: grid; grid-template-columns: 76px 1fr; gap: 12px; align-items: center; padding: 10px;
    border: 1.5px solid var(--control); border-radius: var(--radius-sm); cursor: pointer; font-weight: 400;
  }
  .board-option.on { border-color: var(--focus); box-shadow: 0 0 0 2px var(--focus); }
  .board-option:has(input:focus-visible) { outline: 3px solid var(--focus); outline-offset: 2px; }
  .board-option input { position: absolute; opacity: 0; width: 1px; height: 1px; }
  .info { display: grid; gap: 2px; min-width: 0; }
  .see { justify-self: start; padding: 4px 0; }
  .sample { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
