<script lang="ts">
  import { t } from '$lib/i18n/index.svelte';
  import type { Board, GameState } from '$lib/types';

  let { board, state, squareId, actions, busy = false, onact }: {
    board: Board; state: GameState; squareId: string; actions: string[]; busy?: boolean;
    onact: (type: string, square: string) => void;
  } = $props();

  const square = $derived(board.squares.find((s) => s.id === squareId)!);
  const prop = $derived(state.properties[squareId]);
  const group = $derived(board.groups.find((g) => g.id === square.group));
  const mortgageValue = $derived(Math.floor((square.price ?? 0) / 2));
  const unmortgageCost = $derived(mortgageValue + Math.ceil((mortgageValue * (state.rules.unmortgage_interest_pct ?? 10)) / 100));
  const labels = $derived({
    build: prop?.level === 4 ? t('act.hotel', { n: group?.build_cost ?? 0 }) : t('act.build', { n: group?.build_cost ?? 0 }),
    sell_building: t('act.sell', { n: Math.floor((group?.build_cost ?? 0) / 2) }),
    mortgage: t('act.mortgage', { n: mortgageValue }),
    unmortgage: t('act.unmortgage', { n: unmortgageCost })
  } as Record<string, string>);
</script>

<div class="acts">
  {#each actions as a (a)}
    <button class="small" class:secondary={a !== 'build'} disabled={busy} onclick={() => onact(a, squareId)}>{labels[a] ?? a}</button>
  {/each}
</div>

<style>
  .acts { display: flex; flex-wrap: wrap; gap: 6px; }
</style>
