<script lang="ts">
  /* How many times each roll came up, from 2 to 12. The tallest says its number; the others, on touch or hover. */
  import { t } from '$lib/i18n/index.svelte';

  let { sums }: { sums: number[] } = $props();
  const most = $derived(Math.max(...sums, 1));
  const best = $derived(sums.indexOf(most) + 2);
  let on = $state<number | null>(null);
  const shown = $derived(on ?? best);
  const text = (sum: number) => t('num.sum_one', { sum, n: sums[sum - 2] });
</script>

<figure>
  <figcaption><strong>{t('num.sums', { sum: best })}</strong><span class="muted small" aria-hidden="true">{text(shown)}</span></figcaption>
  <ul onpointerleave={() => (on = null)}>
    {#each sums as n, i (i)}
      <li class:on={shown === i + 2} onpointerenter={() => (on = i + 2)} onpointerdown={() => (on = i + 2)}>
        <span class="vh">{text(i + 2)}</span>
        <span class="bar" aria-hidden="true"><i style="height: {(n / most) * 100}%"></i></span>
        <span class="sum" aria-hidden="true">{i + 2}</span>
      </li>
    {/each}
  </ul>
</figure>

<style>
  figure { margin: 16px 0 0; }
  figcaption { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 2px 12px; margin-bottom: 8px; }
  ul { display: grid; grid-template-columns: repeat(11, minmax(0, 1fr)); margin: 0; padding: 0; list-style: none; }
  li { position: relative; display: grid; justify-items: center; }
  .bar { display: flex; align-items: flex-end; width: calc(100% - 2px); max-width: 24px; height: 96px; border-bottom: 1px solid var(--line); }
  .bar i { display: block; width: 100%; border-radius: 4px 4px 0 0; background: var(--accent); opacity: 0.55; }
  .on .bar i { opacity: 1; }
  .sum { padding-top: 4px; font-size: 0.85rem; color: var(--muted); font-variant-numeric: tabular-nums; }
  .on .sum { color: var(--text); font-weight: 700; }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
