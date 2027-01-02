<script lang="ts">
  /* How your «Perdón divino» went: a miracle, or God had the phone on silent. At the BoyBerry, whoever you prayed to. */
  import { onMount } from 'svelte';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { idolName, prayerIcon, type Idol } from '$lib/prayer';
  import { play } from '$lib/sound';
  import { ui } from '$lib/theme.svelte';
  import KeyHint from './KeyHint.svelte';

  let { heard, amount, find, to, idol, two = false, quip = null, onclose }: {
    heard: boolean; amount: number; find: string; to: string | null;
    idol: Idol | null;
    /** only two left: the answer came at once */
    two?: boolean;
    /** what they say: an idol, always; God, with only two left */
    quip?: string | null; onclose: () => void;
  } = $props();
  const key = $derived(heard ? 'heard' : 'silent');
  let ok: HTMLButtonElement;
  onMount(() => {
    play(heard ? 'pray' : 'error');
    ok?.focus();
  });
</script>

<div class="overlay" role="dialog" aria-modal="true" aria-labelledby="pray-result-title" tabindex="-1" onkeydown={(e) => e.key === 'Escape' && onclose()}>
  <div class="card dialog stack result">
    <Icon name={prayerIcon(idol)} size="5em" />
    <h2 id="pray-result-title">{t(two ? `pray.two.${key}.title` : `pray.${key}.title`, { idol: idolName(idol) })}</h2>
    {#if quip}<p class="quip">{quip}</p>{/if}
    <p>{t(quip && !heard ? 'pray.two.silent.body' : `pray.${key}.body`, { amount, to, find })}</p>
    <button bind:this={ok} onclick={onclose}>{t(`pray.${key}.ok`)}{#if ui.shortcuts}<KeyHint k="Space" />{/if}</button>
  </div>
</div>

<style>
  .overlay { position: fixed; inset: 0; z-index: 60; background: var(--scrim); display: grid; place-items: center; padding: 16px; }
  .result { max-width: 380px; width: 100%; justify-items: center; text-align: center; border-left: 6px solid var(--icon-2); }
  .result h2, .result p { margin: 0; }
  .result .quip { font-size: 1.15rem; font-style: italic; line-height: 1.35; margin: 8px 0; text-wrap: balance; }
</style>
