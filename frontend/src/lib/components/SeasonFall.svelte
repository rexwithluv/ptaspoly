<script lang="ts">
  /*
   * What falls behind the page on a holiday: snow in Nadal, confetti in Entroido… Only decoration: behind
   * everything, out of reach of the mouse and of screen readers, and still with reduced motion.
   */
  import type { Season } from '$lib/season';

  let { season }: { season: Season } = $props();

  const COLORS: Record<Season, string[]> = {
    nadal: [''],
    entroido: ['#e0a92a', '#c0532d', '#7b3f9e', '#2f8f5b', '#2961a1', '#c2356f'],
    orgullo: ['#d8342c', '#ee8130', '#e9bb1c', '#2f8f4b', '#2a62b8', '#7d3b98'],
    sanxoan: ['#ff9b3d', '#ffc65c', '#f0642a'],
    samain: ['#c8641e', '#a8431f', '#8a5a1c', '#d1902a']
  };
  // spread evenly, without looking lined up; the same at every visit
  const part = (i: number, k: number) => (i * k) % 1;
  const bits = $derived(Array.from({ length: 60 }, (_, i) => ({
    x: part(i + 0.5, 0.618034) * 100, y: part(i + 0.3, 0.414214) * 100, size: 9 + part(i, 0.7548) * 13, time: 17 + part(i, 0.5698) * 17,
    drift: (part(i, 0.3247) - 0.5) * 18, color: COLORS[season][i % COLORS[season].length], alt: i % 3 === 0
  })));
</script>

<div class="fall {season}" aria-hidden="true">
  {#each bits as b, i (i)}
    <span class:alt={b.alt} style="--x: {b.x}vw; --y: {b.y}; --size: {b.size}px; --time: {b.time}s; --drift: {b.drift}vw; {b.color ? `color: ${b.color}` : ''}">
      {#if season === 'nadal' && !b.alt}
        <svg viewBox="0 0 24 24"><path d="M12 2v20M3.300 7l17.400 10M3.300 17 20.700 7M12 6.500 9.500 4M12 6.500 14.500 4M12 17.500 9.500 20M12 17.500l2.500 2.500M7.200 9.300 3.800 10M7.200 9.300 6.300 5.900M16.800 14.700l3.400-.7M16.800 14.700l.9 3.400M7.200 14.700 3.800 14M7.200 14.700l-.9 3.400M16.800 9.300l3.400.7M16.800 9.300l.9-3.400" fill="none" stroke="currentColor" stroke-width="1.800" stroke-linecap="round" /></svg>
      {:else if season === 'samain'}
        {#if b.alt}<svg viewBox="0 0 32 18" class="bat"><path d="M16 5l1.500-3 1 3q3-3.500 12.500-3-3.500 3-3.500 8-3.500-2-5.500.5-1.500-1.500-3 0L16 15l-3-4.500q-1.500-1.500-3 0-2-2.500-5.500-.5 0-5-3.500-8 9.500-.5 12.500 3l1-3z" fill="currentColor" /></svg>
        {:else}<svg viewBox="0 0 24 24"><path d="M12 1q1.500 3 4 3.500-.5 2 1.500 3 3 .5 4.500 2.500-2 1.500-2 3.500-2.500 0-3.500 2.500-2.500-.5-4 .8L12 23l-.6-6.200q-1.500-1.300-4-.8-1-2.500-3.500-2.500 0-2-2-3.500 1.500-2 4.500-2.500 2-1 1.500-3 2.600-.5 4.100-3.500z" fill="currentColor" /></svg>{/if}
      {/if}
    </span>
  {/each}
</div>

<style>
  .fall { position: fixed; inset: 0; z-index: -1; overflow: hidden; pointer-events: none; contain: strict; }
  span { position: absolute; left: var(--x); top: 0; width: var(--size); height: var(--size); line-height: 0; will-change: transform;
    animation: fall var(--time) linear calc(var(--y) * var(--time) / -100) infinite; }
  svg { width: 100%; height: 100%; overflow: visible; }
  @keyframes fall { from { transform: translate3d(0, -6vh, 0) rotate(0); } to { transform: translate3d(var(--drift), 106vh, 0) rotate(300deg); } }

  /* snow: white where the page is dark enough for it to show, and the blue of a shadow on the pale themes */
  .nadal { color: #fff; }
  .nadal span { opacity: 0.8; }
  .nadal .alt { width: calc(var(--size) * 0.42); height: calc(var(--size) * 0.42); border-radius: 50%; background: currentColor; }
  :global(:root[data-mode='light']:is([data-skin='casina'], [data-skin='rua'])) .nadal { color: #a9bfd6; }
  :global(:root[data-mode='light'][data-skin='burbuja']) .nadal { color: #f3a9c8; }
  :global(:root[data-mode='dark']) .nadal span { opacity: 0.26; }

  :is(.entroido, .orgullo) span { width: calc(var(--size) * 0.75); height: calc(var(--size) * 0.45); background: currentColor; border-radius: 1px; opacity: 0.6; }
  :is(.entroido, .orgullo) .alt { width: calc(var(--size) * 0.5); height: calc(var(--size) * 0.5); border-radius: 50%; }
  .samain span { opacity: 0.5; }
  .samain .alt { color: var(--text) !important; width: calc(var(--size) * 1.7); height: var(--size); opacity: 0.3; }
  /* the sparks of the bonfire go up */
  .sanxoan span { width: calc(var(--size) * 0.36); height: calc(var(--size) * 0.36); border-radius: 50%; background: currentColor; box-shadow: 0 0 9px 2px currentColor; opacity: 0.65; animation-direction: reverse; animation-duration: calc(var(--time) * 0.6); }
  :global(:root[data-mode='dark']) :is(.entroido, .orgullo, .samain) span:not(.alt) { opacity: 0.4; }

  @media (max-width: 640px) { span:nth-child(n + 19) { display: none; } }
  @media (prefers-reduced-motion: reduce) { span { animation: none !important; transform: translateY(calc(var(--y) * 1vh)) rotate(calc(var(--y) * 7deg)); } }
  :global(:root[data-motion='reduced']) .fall span { animation: none !important; transform: translateY(calc(var(--y) * 1vh)) rotate(calc(var(--y) * 7deg)); }
  :global(:root[data-contrast='more']) .fall { display: none; }
  @media print { .fall { display: none; } }
</style>
