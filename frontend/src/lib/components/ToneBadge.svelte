<script lang="ts">
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import type { Tone } from '$lib/types';

  /** Who a board or a game is for (#23): always in words, never only with a colour. */
  let { tone }: { tone: Tone } = $props();
</script>

<span class="tone" class:adult={tone === 'adult'}>
  {#if tone !== 'adult'}<Icon name={tone === 'spicy' ? 'pepper' : 'people'} size="18px" />{/if}{t(`tone.${tone}`)}
</span>

<style>
  .tone {
    display: inline-flex; align-items: center; gap: 6px; width: fit-content; padding: 2px 8px; font-size: 0.92rem; font-weight: 700; line-height: 1.35;
    color: var(--text); background: var(--surface-2); border: 1.5px solid var(--control); border-radius: min(var(--radius-sm), 6px);
  }
  .tone :global(svg) { flex: none; }
  .adult { color: var(--surface); background: var(--text); border-color: var(--text); font-family: var(--f-num); }
</style>
