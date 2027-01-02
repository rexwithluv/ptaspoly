<script lang="ts">
  import { onMount } from 'svelte';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { groupThousands } from '$lib/money';
  import { play } from '$lib/sound';
  import { ui } from '$lib/theme.svelte';
  import KeyHint from './KeyHint.svelte';

  /*
   * Your bankruptcy, explained: a payment you could not cover even selling and mortgaging
   * everything (the engine decides it at once; this says why, with the figures).
   */
  let { owed, had, to, transferred, hospital = false, onclose }: {
    owed: number; had: number; to: string | null; transferred: number; hospital?: boolean; onclose: () => void;
  } = $props();
  let ok: HTMLButtonElement;
  onMount(() => {
    play('error');
    ok?.focus();
  });
</script>

<div class="overlay" role="dialog" aria-modal="true" aria-labelledby="bankrupt-title" tabindex="-1" onkeydown={(e) => e.key === 'Escape' && onclose()}>
  <div class="card dialog stack broke">
    {#if hospital}<Icon name="beaten" size="5em" />{/if}
    <h2 id="bankrupt-title" class="row">{#if !hospital}<Icon name="broke" size="1.3em" />{/if}{t('bankrupt.title')}</h2>
    <!-- «Noche de farolas»: it was the wrong streetlight -->
    <p>{hospital ? t('bankrupt.hospital') : t('bankrupt.why')}</p>
    <dl class="sum num">
      <dt>{to ? t('bankrupt.owed_to', { to }) : t('bankrupt.owed')}</dt><dd>{groupThousands(owed)}</dd>
      <dt>{t('bankrupt.had')}</dt><dd>{groupThousands(had)}</dd>
      <dt class="total">{t('bankrupt.short')}</dt><dd class="total minus">{t('common.pesetas', { n: owed - had })}</dd>
    </dl>
    <p>{to ? t(transferred > 0 ? 'bankrupt.to' : 'bankrupt.to_props', { to, n: transferred }) : t('bankrupt.to_bank')}</p>
    <p class="small muted">{t('bankrupt.after')}</p>
    <button bind:this={ok} onclick={onclose}>{t('common.ok')}{#if ui.shortcuts}<KeyHint k="Space" />{/if}</button>
  </div>
</div>

<style>
  .overlay { position: fixed; inset: 0; z-index: 60; background: var(--scrim); display: grid; place-items: center; padding: 16px; }
  .broke { max-width: 420px; width: 100%; border-left: 6px solid var(--bad); }
  .broke h2 { margin: 0; gap: 8px; color: var(--bad); }
  .broke p { margin: 0; }
  .broke > button { justify-self: start; }
  .sum { display: grid; grid-template-columns: 1fr auto; gap: 2px 12px; margin: 0; background: var(--surface-2); border-radius: var(--radius-sm, 6px); padding: 8px 10px; }
  .sum dt, .sum dd { margin: 0; }
  .sum dd { text-align: right; font-weight: 700; }
  .sum .total { border-top: 1.5px solid var(--text); padding-top: 3px; font-weight: 800; }
  .minus { color: var(--bad); }
</style>
