<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { api, ApiError } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import { errorMessage, loc, t } from '$lib/i18n/index.svelte';

  let boards = $state<{ id: string; name: Record<string, string> }[]>([]);
  let name = $state('');
  let boardId = $state('default');
  let timeout = $state(1440);
  let maxRounds = $state<number | null>(null);
  let cash = $state(1500);
  let auctions = $state(true);
  let offTurn = $state(true);
  let error = $state<string | null>(null);
  let busy = $state(false);
  const TIMEOUTS = [60, 240, 720, 1440, 2880, 4320];

  onMount(async () => { boards = await api('/boards'); });

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    busy = true;
    error = null;
    try {
      const g = await api('/games', {
        method: 'POST',
        body: {
          name, board_id: boardId,
          settings: {
            turn_timeout_minutes: timeout,
            rules: {
              starting_cash: cash, max_rounds: maxRounds || null, auction_mode: auctions ? 'sealed' : 'off',
              off_turn_management: offTurn, manual_debts: offTurn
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
    {#if boards.length > 1}
      <label>{t('new.board')}<select bind:value={boardId}>{#each boards as b}<option value={b.id}>{loc(b.name)}</option>{/each}</select></label>
    {/if}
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
    <button type="submit" disabled={busy}>{t('new.create')}</button>
  </form>
</div>
