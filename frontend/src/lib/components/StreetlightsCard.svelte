<script lang="ts">
  /*
   * «Noche de farolas» (optional rule): a debt you cannot cover even selling everything, once
   * per game. Three streetlights: two hide a client who pays it, one a beating. The server
   * decides which is which when you pick, so there is nothing to peek at here.
   * With «cuando quiera» (streetlights_anytime) you may also go by choice, with no debt: then
   * the fair client pays the salary and a beating leaves you at 0 (rarely, robbed as well).
   */
  import { i18n, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { lampIcon } from '$lib/icons/square-icon';

  let { amount, missing, to, busy, onpick, free = false, salary = 200 }: {
    amount: number; missing: number; to: string | null; busy: boolean; onpick: (choice: number) => void;
    free?: boolean; salary?: number;
  } = $props();
</script>

<div class="card stack lamps" role="region" aria-labelledby="lamps-title">
  <h2 id="lamps-title" class="row"><Icon name="night" size="1.8em" />{t('lamps.title')}</h2>
  {#if free}
    <p>{t('lamps.free_owe')}</p>
    <p class="small">{t('lamps.free_how', { salary })}</p>
  {:else}
    <p>{t('lamps.owe', { amount, missing, to })}</p>
    <p class="small">{t('lamps.how')}</p>
  {/if}
  <div class="three">
    {#each [0, 1, 2] as n (n)}
      <button class="lamp secondary" disabled={busy} onclick={() => onpick(n)}>
        <Icon name={lampIcon(i18n.voice)} size="3.4em" />
        <span>{t('lamps.pick', { n: n + 1 })}</span>
      </button>
    {/each}
  </div>
  <p class="muted small">{t('lamps.auto')}</p>
</div>

<style>
  .lamps { border-left: 6px solid var(--icon-2); }
  .lamps h2 { margin: 0; gap: 8px; }
  .lamps p { margin: 0; }
  .three { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .lamp { display: grid; justify-items: center; gap: 4px; padding: 10px 4px; min-height: 96px; margin: 0; }
  .lamp:hover:not(:disabled) { transform: translateY(-2px); }
</style>
