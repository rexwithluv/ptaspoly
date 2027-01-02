<script lang="ts">
  import { askConfirm } from '$lib/confirm.svelte';
  import { loc, t } from '$lib/i18n/index.svelte';
  import { unmortgageCost as unmortgageCostOf } from '$lib/squares';
  import KeyHint from './KeyHint.svelte';
  import type { Board, GameState } from '$lib/types';

  let { board, state, squareId, actions, keys, busy = false, onact }: {
    board: Board; state: GameState; squareId: string; actions: string[]; /** the key of each action */ keys?: (string | undefined)[]; busy?: boolean;
    onact: (type: string, square: string) => void;
  } = $props();

  const square = $derived(board.squares.find((s) => s.id === squareId)!);
  const prop = $derived(state.properties[squareId]);
  const group = $derived(board.groups.find((g) => g.id === square.group));
  const mortgageValue = $derived(Math.floor((square.price ?? 0) / 2));
  const unmortgageCost = $derived(unmortgageCostOf(square, state.rules));
  const sellValue = $derived(Math.floor((group?.build_cost ?? 0) / 2));
  const labels = $derived({
    build: prop?.level === 4 ? t('act.hotel', { n: group?.build_cost ?? 0 }) : t('act.build', { n: group?.build_cost ?? 0 }),
    sell_building: t('act.sell', { n: sellValue }),
    mortgage: t('act.mortgage', { n: mortgageValue }),
    unmortgage: t('act.unmortgage', { n: unmortgageCost })
  } as Record<string, string>);
  /** mortgaging and selling are hard to undo: say what happens and ask first */
  async function run(type: string) {
    const name = loc(square.name);
    let ok = true;
    if (type === 'mortgage') {
      ok = await askConfirm({
        title: t('confirm.mortgage.title', { sq: name }),
        body: t('confirm.mortgage.body', { n: mortgageValue, back: unmortgageCost }),
        confirm: t('act.mortgage', { n: mortgageValue })
      });
    } else if (type === 'sell_building') {
      ok = await askConfirm({
        title: t('confirm.sell.title', { sq: name }),
        body: t(prop?.level === 5 ? 'confirm.sell.hotel' : 'confirm.sell.house', { n: sellValue }),
        confirm: t('act.sell', { n: sellValue })
      });
    }
    if (ok) onact(type, squareId);
  }
</script>

<div class="acts">
  {#each actions as a, i (a)}
    <button class="small" class:secondary={a !== 'build'} disabled={busy} onclick={() => run(a)} aria-keyshortcuts={keys?.[i]}>{labels[a] ?? a}{#if keys?.[i]}<KeyHint k={keys[i]} />{/if}</button>
  {/each}
</div>

<style>
  .acts { display: flex; flex-wrap: wrap; gap: 6px; }
</style>
