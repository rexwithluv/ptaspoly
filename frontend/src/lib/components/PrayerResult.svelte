<script lang="ts">
  /* How your «Perdón divino» went: a miracle, or God had the phone on silent. */
  import { onMount } from 'svelte';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { play } from '$lib/sound';

  let { heard, amount, find, to, onclose }: { heard: boolean; amount: number; find: string; to: string | null; onclose: () => void } = $props();
  const key = $derived(heard ? 'heard' : 'silent');
  let ok: HTMLButtonElement;
  onMount(() => {
    play(heard ? 'pray' : 'error');
    ok?.focus();
  });
</script>

<div class="overlay" role="dialog" aria-modal="true" aria-labelledby="pray-result-title">
  <div class="card dialog stack result">
    <Icon name="pray" size="5em" />
    <h2 id="pray-result-title">{t(`pray.${key}.title`)}</h2>
    <p>{t(`pray.${key}.body`, { amount, to, find })}</p>
    <button bind:this={ok} onclick={onclose}>{t(`pray.${key}.ok`)}</button>
  </div>
</div>

<style>
  .overlay { position: fixed; inset: 0; z-index: 60; background: var(--scrim); display: grid; place-items: center; padding: 16px; }
  .result { max-width: 380px; width: 100%; justify-items: center; text-align: center; border-left: 6px solid var(--icon-2); }
  .result h2, .result p { margin: 0; }
</style>
