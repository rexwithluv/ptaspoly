<script lang="ts">
  /* How your «Noche de farolas» went, when a client paid (the beating is told by BankruptNotice). */
  import { onMount } from 'svelte';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { play } from '$lib/sound';

  let { outcome, tip, onclose }: { outcome: 'generous' | 'vip' | 'fair'; tip: number; onclose: () => void } = $props();
  const ICON = { generous: 'client', vip: 'vip', fair: 'client-fair' } as const;
  let ok: HTMLButtonElement;
  onMount(() => {
    play(outcome === 'fair' ? 'stamp' : 'coin');
    ok?.focus();
  });
</script>

<div class="overlay" role="dialog" aria-modal="true" aria-labelledby="lamps-result-title">
  <div class="card dialog stack result">
    <Icon name={ICON[outcome]} size="6em" />
    <h2 id="lamps-result-title">{t(`lamps.${outcome}.title`)}</h2>
    <p>{t(`lamps.${outcome}.body`, { tip })}</p>
    <button bind:this={ok} onclick={onclose}>{t('common.ok')}</button>
  </div>
</div>

<style>
  .overlay { position: fixed; inset: 0; z-index: 60; background: var(--scrim); display: grid; place-items: center; padding: 16px; }
  .result { max-width: 380px; width: 100%; justify-items: center; text-align: center; border-left: 6px solid var(--icon-2); }
  .result h2, .result p { margin: 0; }
</style>
