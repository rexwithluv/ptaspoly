<script lang="ts">
  import { loc, t } from '$lib/i18n/index.svelte';
  import type { Board, GameState, Participant } from '$lib/types';

  let { board, state, participants, index, onclose }: {
    board: Board; state: GameState; participants: Participant[]; index: number; onclose: () => void;
  } = $props();

  const square = $derived(board.squares[index]);
  const prop = $derived(state.properties[square.id]);
  const owner = $derived(prop?.owner ? participants.find((p) => p.engine_id === prop.owner) : null);
  const group = $derived(board.groups.find((g) => g.id === square.group));
  const card = $derived(square.type === 'chance' || square.type === 'community' ? board.decks[square.type] : null);
</script>

<div class="backdrop" onclick={onclose} role="presentation"></div>
<div class="sheet card" role="dialog" aria-modal="true" aria-label={loc(square.name)}>
  {#if group}<div class="band" style="background:{group.color}">{loc(group.name)}</div>{/if}
  <h2>{loc(square.name)}</h2>
  {#if square.price}
    <p>{t('game.price', { n: square.price })} · {owner ? t('game.owner', { name: owner.name }) : t('game.unowned')}
      {#if prop?.mortgaged}· <strong>{t('game.mortgaged')}</strong>{/if}
    </p>
  {/if}
  {#if square.type === 'street' && square.rents}
    <h3>{t('game.rent_table')}</h3>
    <table>
      <tbody>
        <tr class:on={prop?.level === 0}><td>{t('game.rent_base')}</td><td>{square.rents[0]} pta</td></tr>
        {#each [1, 2, 3, 4] as n}
          <tr class:on={prop?.level === n}><td>{t('game.rent_houses', { n })}</td><td>{square.rents[n]} pta</td></tr>
        {/each}
        <tr class:on={prop?.level === 5}><td>{t('game.rent_hotel')}</td><td>{square.rents[5]} pta</td></tr>
      </tbody>
    </table>
    {#if group}<p class="muted small">{t('game.build_cost', { n: group.build_cost })}</p>{/if}
  {:else if square.type === 'transit' && square.rents}
    <ul>{#each square.rents as rent, i}<li>{t('game.transit_rent', { n: i + 1, rent })}</li>{/each}</ul>
  {:else if square.type === 'utility' && square.multipliers}
    <ul>{#each square.multipliers as mult, i}<li>{t('game.utility_rent', { n: i + 1, mult })}</li>{/each}</ul>
  {:else if square.type === 'tax'}
    <p>{t('game.tax', { n: square.amount })}</p>
  {:else if card}
    <p class="muted">{loc(card.name)} · {card.cards.length}</p>
  {/if}
  <button class="secondary" onclick={onclose}>{t('common.close')}</button>
</div>

<style>
  .backdrop { position: fixed; inset: 0; background: rgb(0 0 0 / 0.3); z-index: 20; }
  .sheet {
    position: fixed; z-index: 21; left: 50%; bottom: 0; transform: translateX(-50%);
    width: min(520px, 100%); border-radius: 20px 20px 0 0; max-height: 80dvh; overflow: auto;
    padding-bottom: calc(16px + env(safe-area-inset-bottom));
    animation: up 0.2s ease;
  }
  @media (min-width: 900px) { .sheet { bottom: auto; top: 50%; transform: translate(-50%, -50%); border-radius: 20px; } }
  @keyframes up { from { transform: translate(-50%, 40%); opacity: 0; } }
  .band { margin: -16px -16px 12px; padding: 10px 16px; color: #fff; font-weight: 800; border-radius: 20px 20px 0 0; text-shadow: 0 1px 2px rgb(0 0 0 / 0.3); }
  table { width: 100%; border-collapse: collapse; margin-bottom: 8px; }
  td { padding: 4px 0; border-bottom: 1px solid var(--border); }
  td:last-child { text-align: right; font-weight: 700; }
  tr.on td { color: var(--moss); font-weight: 800; }
</style>
