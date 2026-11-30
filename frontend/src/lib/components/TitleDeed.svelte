<script lang="ts">
  import Icon from '$lib/components/Icon.svelte';
  import { ptas } from '$lib/money';
  import { loc, t } from '$lib/i18n/index.svelte';
  import type { Board, Square } from '$lib/types';

  let { board, square, level = -1, stamped = false }: { board: Board; square: Square; level?: number; stamped?: boolean } = $props();
  const group = $derived(board.groups.find((g) => g.id === square.group));
  const gIndex = $derived(group ? board.groups.indexOf(group) + 1 : 0);
  const color = $derived(group ? `var(--g${gIndex}, ${group.color})` : 'var(--accent-2)');
</script>

<div class="deed paper" style="--gc: {color}">
  <div class="head">
    <small>{group ? t('deed.title_group', { group: loc(group.name) }) : t('deed.title')}</small>
    <b>{loc(square.name)}</b>
  </div>
  {#if square.type === 'street' && square.rents}
    <table>
      <tbody>
        <tr class:on={level === 0}><td>{t('game.rent_base')}</td><td class="num price">{ptas(square.rents[0])}</td></tr>
        {#each [1, 2, 3, 4] as n (n)}
          <tr class:on={level === n}><td>{t('game.rent_houses', { n })}</td><td class="num price">{ptas(square.rents[n])}</td></tr>
        {/each}
        <tr class:on={level === 5}><td>{t('game.rent_hotel')}</td><td class="num price">{ptas(square.rents[5])}</td></tr>
      </tbody>
    </table>
    <div class="foot small"><span>{t('deed.build', { n: group?.build_cost ?? 0 })}</span><span>{t('deed.mortgage', { n: Math.floor((square.price ?? 0) / 2) })}</span></div>
  {:else if square.type === 'transit' && square.rents}
    <table><tbody>{#each square.rents as rent, i (i)}<tr><td>{t('game.transit_rent_row', { n: i + 1 })}</td><td class="num price">{ptas(rent)}</td></tr>{/each}</tbody></table>
  {:else if square.type === 'utility' && square.multipliers}
    <table><tbody>{#each square.multipliers as mult, i (i)}<tr><td>{t('game.transit_rent_row', { n: i + 1 })}</td><td class="num">{mult} × <Icon name="dice" label={t('game.dice_total')} /></td></tr>{/each}</tbody></table>
  {/if}
  {#if stamped}<div class="stamp">{t('deed.stamp')}</div>{/if}
</div>

<style>
  .deed { position: relative; border: 2px solid var(--text); border-radius: calc(var(--radius) * 0.5); overflow: hidden; background-color: var(--sq-bg); color: var(--text); }
  :global(:root[data-skin='rua']) .deed { border-width: 1px; }
  :global(:root[data-skin='duro']) .deed { border: 2px solid var(--text); border-radius: 4px; }
  .head { background: var(--gc); color: var(--text); padding: 10px; text-align: center; }
  /* the name sits on a paper label so it reads on any group colour */
  .head > * { background: var(--sq-bg); padding: 0 8px; border-radius: 3px; display: inline-block; }
  :global(:root[data-skin='duro']) .head { border-bottom: 1.5px solid var(--text); text-shadow: none; }
  :global(:root[data-skin='tradicional']) .head { border-bottom: 2px solid var(--text); }
  .head small { display: table; margin: 0 auto 4px; font-family: var(--f-label); text-transform: uppercase; letter-spacing: 0.1em; font-size: 0.7rem; opacity: 0.95; }
  .head b { font-family: var(--f-display); font-weight: var(--display-weight); font-size: 1.25rem; text-transform: var(--display-case); }
  table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
  td { padding: 5px 12px; border-bottom: 1px solid var(--line); }
  td:last-child { text-align: right; font-weight: 800; }
  tr.on td { color: var(--accent); font-weight: 800; }
  .foot { padding: 8px 12px; color: var(--muted); display: flex; justify-content: space-between; gap: 8px; }
  .stamp {
    position: absolute; top: 42%; left: 50%; transform: translate(-50%, -50%) rotate(-14deg); border: 4px solid var(--stamp);
    color: var(--stamp); font-family: var(--f-display); font-weight: 800; font-size: 1.9rem; padding: 2px 14px; border-radius: 8px;
    text-transform: uppercase; background: color-mix(in oklab, var(--sq-bg) 70%, transparent);
    animation: stamp 0.45s cubic-bezier(0.2, 1.4, 0.4, 1) both;
  }
  @keyframes stamp { from { transform: translate(-50%, -50%) rotate(-14deg) scale(2.2); opacity: 0; } }
</style>
