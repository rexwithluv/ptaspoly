<script lang="ts">
  /* How your «Perdón divino» went: a miracle, or God had the phone on silent. */
  import { onMount } from 'svelte';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { prayerIcon } from '$lib/prayer';
  import { play } from '$lib/sound';

  let { heard, amount, find, to, quip = null, onclose }: {
    heard: boolean; amount: number; find: string; to: string | null;
    /** only two left: God answered at once, and says why */
    quip?: string | null; onclose: () => void;
  } = $props();
  const key = $derived(heard ? 'heard' : 'silent');
  let ok: HTMLButtonElement;
  onMount(() => {
    play(heard ? 'pray' : 'error');
    ok?.focus();
  });
</script>

<div class="overlay" role="dialog" aria-modal="true" aria-labelledby="pray-result-title">
  <div class="card dialog stack result">
    <Icon name={prayerIcon()} size="5em" />
    <h2 id="pray-result-title">{t(quip ? `pray.two.${key}.title` : `pray.${key}.title`)}</h2>
    {#if quip}<p class="quip">{quip}</p>{/if}
    <p>{t(quip && !heard ? 'pray.two.silent.body' : `pray.${key}.body`, { amount, to, find })}</p>
    <button bind:this={ok} onclick={onclose}>{t(`pray.${key}.ok`)}</button>
  </div>
</div>

<style>
  .overlay { position: fixed; inset: 0; z-index: 60; background: var(--scrim); display: grid; place-items: center; padding: 16px; }
  .result { max-width: 380px; width: 100%; justify-items: center; text-align: center; border-left: 6px solid var(--icon-2); }
  .result h2, .result p { margin: 0; }
  .result .quip { font-size: 1.15rem; font-style: italic; line-height: 1.35; margin: 8px 0; text-wrap: balance; }
</style>
