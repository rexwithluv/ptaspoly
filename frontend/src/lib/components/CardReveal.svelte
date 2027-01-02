<script lang="ts">
  import { onMount } from 'svelte';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { play } from '$lib/sound';
  import { ui } from '$lib/theme.svelte';
  import KeyHint from './KeyHint.svelte';

  let { deck, deckName, icon, text, who, note = null, onclose }: { deck: string; deckName: string; icon: string; text: string; who: string; note?: string | null; onclose: () => void } = $props();
  let flipped = $state(false);
  let el: HTMLDivElement;
  let ok: HTMLButtonElement;
  // the keys come here from the start, and give the focus back when it closes
  onMount(() => {
    play('swish');
    const previous = document.activeElement as HTMLElement | null;
    el.focus();
    const id = setTimeout(() => (flipped = true), 450);
    return () => {
      clearTimeout(id);
      if (el.contains(document.activeElement)) previous?.focus?.();
    };
  });
  /** once it has turned over, its button takes the focus: pressing a key too soon does not close a card nobody has
   * read. Not if something else has opened on top meanwhile. */
  function turned(e: TransitionEvent) {
    if (e.target === e.currentTarget && flipped && document.activeElement === el) ok.focus();
  }
  function key(e: KeyboardEvent) {
    if (e.key === 'Escape') {
      e.stopPropagation();
      if (flipped) onclose();
    } else if (e.key === 'Tab') {
      e.preventDefault(); // there is only one button
      if (flipped) ok.focus();
    }
  }
</script>

<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<div bind:this={el} class="overlay" role="dialog" aria-modal="true" aria-label={deckName} aria-describedby="card-text" tabindex="-1" onkeydown={key}>
  <div class="flip" class:on={flipped}>
    <div class="in" ontransitionend={turned}>
      <div class="face back" class:b={deck !== 'chance'}><div><Icon name={icon} size="64px" /><div>{deckName}</div></div></div>
      <div class="face front" class:b={deck !== 'chance'}>
        <small>{deckName} · {who}</small>
        <p id="card-text">{text}</p>
        {#if note}<p class="note" aria-live="polite">{note}</p>{/if}
        <button bind:this={ok} onclick={onclose}>{t('common.ok')}{#if ui.shortcuts}<KeyHint k="Space" />{/if}</button>
      </div>
    </div>
  </div>
</div>

<style>
  .overlay { position: fixed; inset: 0; z-index: 60; background: var(--scrim); display: grid; place-items: center; padding: 16px; outline: none; }
  .flip { width: min(280px, 80vw); aspect-ratio: 0.7; perspective: 1000px; }
  .in { position: relative; width: 100%; height: 100%; transform-style: preserve-3d; transition: transform 0.8s cubic-bezier(0.3, 0.9, 0.3, 1); }
  .flip.on .in { transform: rotateY(180deg); }
  .face { position: absolute; inset: 0; backface-visibility: hidden; border-radius: 18px; display: grid; place-items: center; padding: 22px; text-align: center; }
  .back { background: var(--deck-a); color: var(--deck-a-ink); font-family: var(--f-display); font-weight: var(--display-weight); font-size: 1.6rem; text-transform: var(--display-case); }
  .back.b { background: var(--deck-b); color: var(--deck-b-ink); }
  .front { transform: rotateY(180deg); background: var(--surface-2); color: var(--text); border: 3px solid var(--deck-a); align-content: center; gap: 12px; }
  .front.b { border-color: var(--deck-b); }
  .front small { font-family: var(--f-label); text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); font-weight: 800; }
  .front p { margin: 0; font-size: 1.1rem; }
  .front .note { font-size: 0.95rem; font-weight: 700; }
  :global(:root[data-skin='rua']) .back { background: var(--surface); color: var(--text); border: 1px solid var(--text); }
</style>
