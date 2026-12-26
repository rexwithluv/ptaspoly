<script lang="ts">
  import type { Snippet } from 'svelte';
  import { BOYBERRY_WORD } from '$lib/icons/boyberry-word';
  import Icon from '$lib/icons/Icon.svelte';

  /*
   * The middle of the BoyBerry board: the sign in neon, a mirror ball hanging and a strip curtain.
   * It is a picture of a place at night, so its colours are its own in every theme; what is read
   * (the dice, the last thing that happened) goes on top, on the theme's paper.
   */
  let { decks, dice, children }: {
    /** the icons of the two decks */
    decks: [string, string];
    dice?: Snippet;
    /** the last thing that happened, over the curtain */
    children?: Snippet;
  } = $props();
  const STRIPS = 22;
</script>

<div class="neon" class:rolled={!!dice}>
  <svg class="ball" viewBox="0 0 118 178" aria-hidden="true">
    <path d="M59 0v68" stroke="#03b4d9" stroke-width="3" /><circle cx="65" cy="124" r="50" fill="#03b4d9" />
    <g fill="none" stroke="#fffaf0" stroke-width="3"><circle cx="59" cy="118" r="50" /><ellipse cx="59" cy="118" rx="17" ry="50" /><ellipse cx="59" cy="118" rx="36" ry="50" /><path d="M9 118h100M17 92h84M17 144h84" /></g>
  </svg>
  <span class="deck a" aria-hidden="true"><Icon name={decks[0]} size="60%" /></span>
  <span class="deck b" aria-hidden="true"><Icon name={decks[1]} size="60%" /></span>
  {#if dice}<div class="dice">{@render dice()}</div>{/if}
  <div class="sign" role="img" aria-label="BoyBerry">
    <svg viewBox="17.65 -738 2634.09 972" aria-hidden="true"><path d={BOYBERRY_WORD} /></svg>
  </div>
  <div class="curtain" aria-hidden="true">{#each { length: STRIPS } as _, i (i)}<i></i>{/each}</div>
  {#if children}<div class="note paper">{@render children()}</div>{/if}
</div>

<style>
  /* everything in cqw of the centre itself: the same picture on a phone and on a computer */
  .neon { position: absolute; inset: 0; container-type: size; overflow: hidden; background: radial-gradient(circle at 50% 46%, #2a3390, #141a46 62%); }
  .ball { position: absolute; left: 50%; top: 0; width: 23cqw; transform: translateX(-50%); }
  .sign {
    position: absolute; left: 50%; top: 53cqh; width: 80cqw; box-sizing: border-box; transform: translate(-50%, -50%) rotate(-4deg);
    padding: 4cqw 5cqw 1.8cqw; border: 1cqw solid #fd0274; border-radius: 4cqw; box-shadow: 0 0 3.6cqw #fd0274, inset 0 0 3.6cqw rgb(253 2 116 / 0.55);
  }
  .sign svg { display: block; width: 100%; overflow: visible; filter: drop-shadow(0 0 1.4cqw #c0ed21); }
  .sign path { fill: none; stroke: #c0ed21; stroke-width: 19; stroke-linejoin: round; }
  .curtain { position: absolute; inset: auto 0 0; height: 22cqh; display: flex; }
  .curtain i { flex: 1; background: #fd0274; }
  .curtain i:nth-child(even) { background: #c20058; }

  .deck {
    position: absolute; top: 9cqw; width: 21cqw; aspect-ratio: 1.45; display: grid; place-items: center; border-radius: 1.4cqw; border: 0.5cqw solid #fffaf0;
    --icon-2: currentColor; --icon-fill: transparent; box-shadow: 0.7cqw 0.7cqw 0 rgb(0 0 0 / 0.35); transition: left 0.3s, right 0.3s;
  }
  .deck.a { left: 8cqw; background: #fd0274; color: #141a46; transform: rotate(-6deg); }
  .deck.b { right: 8cqw; background: #c0ed21; color: #141a46; transform: rotate(5deg); }
  /* after a roll the decks go together to one side and the dice take the other: nothing covers the ball */
  .rolled .deck { width: 17cqw; }
  .rolled .deck.a { left: 4cqw; top: 6cqw; }
  .rolled .deck.b { left: 14cqw; right: auto; top: 14cqw; }
  .dice { position: absolute; left: 64cqw; right: 2cqw; top: 9cqw; display: flex; justify-content: center; }

  .note {
    position: absolute; left: 50%; bottom: 3.5cqw; transform: translateX(-50%); box-sizing: border-box; width: max-content; max-width: 92cqw;
    padding: 0.35em 0.7em; background-color: var(--sq-bg); color: var(--text); border: 2px solid #141a46; border-radius: var(--radius-sm);
  }
  .note :global(p) { margin: 0; color: var(--text); overflow-wrap: anywhere; }
</style>
