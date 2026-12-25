<script lang="ts">
  /* What hangs from the bar on a holiday: a string of lights, or bunting. Only decoration, and behind the page: it covers nothing. */
  import type { Season } from '$lib/season';

  let { season, top }: { season: Season; /** the height of the bar it hangs from */ top: number } = $props();

  const LIGHTS: Partial<Record<Season, string[]>> = { nadal: ['#e0483a', '#f2b632', '#3fa45b', '#4a8fe0'], sanxoan: ['#ffb84d', '#ff8a3d'], samain: ['#e8762a', '#b46ad8'] };
  const FLAGS: Partial<Record<Season, string[]>> = { entroido: ['#e0a92a', '#c0532d', '#7b3f9e', '#2f8f5b', '#2961a1', '#c2356f'], orgullo: ['#d8342c', '#ee8130', '#e9bb1c', '#2f8f4b', '#2a62b8', '#7d3b98'] };
  const lights = $derived(LIGHTS[season]);
  const colors = $derived(lights ?? FLAGS[season] ?? []);
  const STEP = 26, SPAN = STEP * 12;
  const sag = (x: number) => 9 * Math.sin((Math.PI * (x % (SPAN / 2))) / (SPAN / 2));
  const id = $derived(`season-${season}`);
</script>

<svg class="string" style="top: {top}px" height="26" width="100%" aria-hidden="true" focusable="false">
  <defs>
    <pattern {id} width={SPAN} height="26" patternUnits="userSpaceOnUse">
      <path d="M0 0Q{SPAN / 4} 18 {SPAN / 2} 0T{SPAN} 0M{SPAN / 2} 0Q{SPAN * 0.75} 18 {SPAN} 0" fill="none" stroke="var(--wire)" stroke-width="1.5" />
      {#each { length: 12 } as _, i (i)}
        {@const x = STEP * (i + 0.5)}{@const c = colors[i % colors.length]}
        {#if lights}
          <g class="bulb" class:odd={i % 2} transform="translate({x} {sag(x) + 1})"><rect x="-2" y="-1" width="4" height="4" rx="1" fill="var(--wire)" /><ellipse class="glow" cy="7.500" rx="7.500" ry="8" fill={c} /><ellipse cy="7.500" rx="3.600" ry="5" fill={c} /><ellipse cx="-1.200" cy="6" rx=".9" ry="1.600" fill="#fff" opacity=".6" /></g>
        {:else}
          <path d="M{x - 7} {sag(x - 7)}L{x + 7} {sag(x + 7)}L{x} {sag(x) + 14}z" fill={c} />
        {/if}
      {/each}
    </pattern>
  </defs>
  <rect width="100%" height="26" fill="url(#{id})" />
</svg>

<style>
  .string { position: fixed; left: 0; z-index: -1; display: block; pointer-events: none; --wire: color-mix(in srgb, var(--text) 75%, transparent); }
  .glow { opacity: 0.3; }
  .bulb { animation: twinkle 4.5s ease-in-out infinite; }
  .bulb.odd { animation-delay: -2.2s; }
  @keyframes twinkle { 50% { opacity: 0.45; } }
  @media (prefers-reduced-motion: reduce) { .bulb { animation: none !important; } }
  :global(:root[data-motion='reduced']) .bulb { animation: none !important; }
  @media print { .string { display: none; } }
</style>
