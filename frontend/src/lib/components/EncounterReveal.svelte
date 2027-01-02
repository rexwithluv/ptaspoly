<script lang="ts">
  /* BoyBerry: on the way out of Cruising you may run into Trakatrá. The whole table sees it, like a card. */
  import { onMount } from 'svelte';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { play } from '$lib/sound';
  import { ui } from '$lib/theme.svelte';
  import KeyHint from './KeyHint.svelte';

  let { text, drink, onclose }: { text: string; /** with a drink for the way */ drink: boolean; onclose: () => void } = $props();
  let ok: HTMLButtonElement;
  onMount(() => {
    play('cheers');
    ok?.focus();
  });
</script>

<div class="overlay" role="dialog" aria-modal="true" aria-labelledby="encounter-title" aria-describedby="encounter-text" tabindex="-1" onkeydown={(e) => e.key === 'Escape' && onclose()}>
  <div class="card dialog meet">
    <div class="scene">
      <h2 id="encounter-title">{t('encounter.title')}</h2>
      {#if drink}<span class="glass"><Icon name="cubata" size="62px" /></span>{/if}
      <div class="bar" aria-hidden="true"></div>
    </div>
    <div class="say">
      <p id="encounter-text">{text}</p>
      {#if drink}<p class="small">{t('encounter.drink')}</p>{/if}
      <button bind:this={ok} onclick={onclose}>{t('encounter.ok')}{#if ui.shortcuts}<KeyHint k="Space" />{/if}</button>
    </div>
  </div>
</div>

<style>
  .overlay { position: fixed; inset: 0; z-index: 60; background: var(--scrim); display: grid; place-items: center; padding: 16px; }
  .meet { width: min(360px, 100%); padding: 0; overflow: hidden; }
  /* a sign in neon over the bar: the colours of the place, as in the middle of the board */
  .scene { position: relative; height: 190px; display: grid; place-items: center; background: radial-gradient(circle at 50% 42%, #2a3390, #141a46 68%); }
  h2 {
    margin: 0 0 26px; padding: 10px 18px 8px; transform: rotate(-4deg); border: 4px solid #fd0274; border-radius: 14px; font-size: clamp(1.9rem, 10vw, 2.7rem); line-height: 1.1;
    color: #d9ff3f; text-shadow: 0 0 6px #c0ed21, 0 0 20px #7da700; box-shadow: 0 0 16px #fd0274, inset 0 0 14px rgb(253 2 116 / 0.55); animation: on 0.9s steps(1) both;
  }
  .glass { position: absolute; right: 22px; bottom: 16px; line-height: 0; color: #fffaf0; --icon-fill: rgb(255 250 240 / 0.28); --icon-2: #e58a06; --icon-sw: 1.5; }
  .bar { position: absolute; inset: auto 0 0; height: 18px; background: #c20058; border-top: 4px solid #fd0274; }
  .say { display: grid; gap: 12px; justify-items: center; padding: 18px 20px 20px; text-align: center; }
  .say p { margin: 0; text-wrap: balance; }
  #encounter-text { font-size: 1.1rem; line-height: 1.4; }
  /* the tube flickers when it comes on */
  @keyframes on { 0% { opacity: 0.25; } 22% { opacity: 1; } 34% { opacity: 0.3; } 48% { opacity: 1; } 56% { opacity: 0.5; } 66% { opacity: 1; } }
  @media (prefers-reduced-motion: reduce) { h2 { animation: none; } }
  :global(:root[data-motion='reduced']) h2 { animation: none; }
</style>
