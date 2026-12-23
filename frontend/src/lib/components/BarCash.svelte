<script lang="ts">
  /*
   * Your money, always in the header of a game (#310): in the turn strip where there is room, under
   * the game's name on a phone. When it changes, by how much shows next to it for a moment: with
   * its sign and in the colour of the text, which reads on every theme's header.
   */
  import { untrack } from 'svelte';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { ptas } from '$lib/money';

  let { cash, label = false }: { cash: number; label?: boolean } = $props();
  let change = $state(0);
  let seen = untrack(() => cash);
  let timer: ReturnType<typeof setTimeout> | undefined;
  $effect(() => {
    if (cash === seen) return;
    // several at once (a salary and then a rent) add up while the first one still shows
    change = untrack(() => change) + cash - seen;
    seen = cash;
    clearTimeout(timer);
    timer = setTimeout(() => (change = 0), 2500);
  });
  $effect(() => () => clearTimeout(timer));
</script>

<span class="bar-cash">
  <span class:vh={!label} class="label">{t('game.bar_cash')}</span>
  <Icon name="coins" size="1.05em" /><span class="n">{ptas(cash)}</span>
  {#if change}<span class="change" aria-hidden="true">{change > 0 ? '+' : '−'}{Math.abs(change)}</span>{/if}
</span>

<style>
  .bar-cash { display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; flex: none; color: var(--text); font-family: var(--f-num); font-weight: 800; font-size: 1rem; }
  .label { font-family: var(--f-body); font-weight: 400; font-size: 0.85rem; color: var(--muted); }
  .change { font-size: 0.85rem; }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
