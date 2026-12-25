<script lang="ts">
  /* The square of the home, dressed for the holiday: a tree and snow, a bonfire, a rainbow… Behind the people. */
  import type { Season } from '$lib/season';

  let { season, night }: { season: Season; night: boolean } = $props();
  const FLAGS: Partial<Record<Season, string[]>> = { entroido: ['#e0a92a', '#c0532d', '#7b3f9e', '#2f8f5b', '#2961a1', '#c2356f'], orgullo: ['#d8342c', '#ee8130', '#e9bb1c', '#2f8f4b', '#2a62b8', '#7d3b98'] };
  const BALLS: [number, number, string][] = [[43, 44, '#e0483a'], [57, 50, '#f2b632'], [38, 68, '#4a8fe0'], [52, 72, '#e0483a'], [64, 66, '#f2b632'], [30, 94, '#f2b632'], [46, 98, '#e0483a'], [60, 94, '#4a8fe0'], [72, 98, '#e0483a']];
</script>

{#snippet pumpkin(x: number, y: number, w: number)}
  <svg class="thing" class:lit={night} style="left: {x}%; bottom: {y}%; width: {w}px" viewBox="0 0 40 36"><path d="M20 9q1-5 5-7l1.500 2.500Q23 6 22.500 9" fill="#5a7a2a" /><ellipse cx="11" cy="21" rx="9.500" ry="12.500" fill="#c8641e" /><ellipse cx="29" cy="21" rx="9.500" ry="12.500" fill="#c8641e" /><ellipse cx="20" cy="21" rx="10.500" ry="13.500" fill="#e8762a" /><path class="face" d="M10 18l5-3 1 5zM30 18l-5-3-1 5zM10 25l3 1 2-1.500 3 2 2-1 2 1 3-2 2 1.500 3-1q-3 7-10 7t-10-7z" /></svg>
{/snippet}

<div class="season {season}" class:night>
  {#if season === 'nadal'}
    <span class="ground"></span>
    <svg class="thing tree" viewBox="0 0 100 130">
      <rect x="44" y="112" width="12" height="16" fill="#6b4423" />
      <path d="M50 10 72 46H62L82 78H70L92 114H8L30 78H18L38 46H28z" fill="#2c6a42" /><path d="M50 10 72 46H62L82 78H70L92 114H54z" fill="#1f5334" />
      <path d="M28 46q22 9 44 0M18 78q32 12 64 0" fill="none" stroke="#f2d98a" stroke-width="2.500" />
      {#each BALLS as [x, y, c], i (i)}<circle class="ball" class:odd={i % 2} cx={x} cy={y} r="4.200" fill={c} />{/each}
      <path d="M50 0l3.800 8 8.700 1-6.500 6 1.800 8.700L50 19.300l-7.800 4.400L44 15l-6.500-6 8.700-1z" fill="#f2b632" />
    </svg>
    <span class="flakes"></span><span class="flakes slow"></span>
  {:else if season === 'sanxoan'}
    <svg class="thing fire" viewBox="0 0 90 90">
      <circle class="halo" cx="45" cy="50" r="42" fill="#ff9b3d" />
      <g class="flame"><path d="M45 6q4 16 16 26 12 11 12 26 0 22-28 22T17 58q0-13 10-22 2 9 8 10-3-22 10-40z" fill="#ee6a24" /><path d="M46 34q2 10 9 16 6 6 6 13 0 13-16 13T30 63q0-8 6-13 1 5 5 6-1-12 5-22z" fill="#ffc65c" /></g>
      <path d="M16 86 72 74M18 74l56 12" stroke="#5a3a1e" stroke-width="7" stroke-linecap="round" />
    </svg>
  {:else if season === 'samain'}
    {@render pumpkin(8, 9, 34)}{@render pumpkin(44, 5, 42)}{@render pumpkin(90, 10, 32)}
    {#each [[22, 20, 40], [66, 12, 30], [80, 30, 24]] as [x, y, w] (x)}<svg class="bat" style="left: {x}%; top: {y}%; width: {w}px" viewBox="0 0 32 18"><path d="M16 5l1.500-3 1 3q3-3.500 12.500-3-3.500 3-3.500 8-3.500-2-5.500.5-1.500-1.500-3 0L16 15l-3-4.500q-1.500-1.500-3 0-2-2.500-5.500-.5 0-5-3.500-8 9.500-.5 12.500 3l1-3z" /></svg>{/each}
  {:else}
    {#if season === 'orgullo'}<svg class="bow" viewBox="0 0 400 160" preserveAspectRatio="xMidYMax slice">{#each FLAGS.orgullo ?? [] as c, i (i)}<circle cx="200" cy="210" r={196 - i * 11} fill="none" stroke={c} stroke-width="11" />{/each}</svg>{/if}
    <svg class="bunting" viewBox="0 0 400 46" preserveAspectRatio="none" height="46">
      <path d="M0 4Q100 40 200 10T400 4" fill="none" stroke="#1f1a14" stroke-width="1.500" vector-effect="non-scaling-stroke" />
    </svg>
    {#if season === 'entroido'}{#each { length: 26 } as _, i (i)}<i class="bit" style="left: {(i * 61.8) % 100}%; animation-duration: {7 + (i % 5) * 1.6}s; --d: {(i * 0.414) % 1}; background: {FLAGS.entroido?.[i % 6]}"></i>{/each}{/if}
    {#each { length: 17 } as _, i (i)}{@const u = (i + 0.5) / 17}<i class="flag" style="left: {u * 100}%; top: {10 + 12 * Math.sin(Math.PI * ((u * 2) % 1)) + (u > 0.5 ? 0 : 2)}px; border-top-color: {(FLAGS[season] ?? [])[i % 6]}"></i>{/each}
  {/if}
</div>

<style>
  .season { position: absolute; inset: 0; }
  .thing { position: absolute; transform: translateX(-50%); height: auto; overflow: visible; }
  .ground { z-index: -1; position: absolute; inset: 63% 0 0; background: radial-gradient(60% 26px at 22% 0, #f4f8fb 98%, transparent), radial-gradient(50% 20px at 78% 0, #f4f8fb 98%, transparent), linear-gradient(#f4f8fb, #d5e0ea); }
  .night .ground { background: radial-gradient(60% 26px at 22% 0, #aebfd6 98%, transparent), radial-gradient(50% 20px at 78% 0, #aebfd6 98%, transparent), linear-gradient(#aebfd6, #7f93b2); }
  .tree { left: 65%; bottom: 24%; width: 82px; }
  .night .tree { filter: drop-shadow(0 0 14px rgb(255 214 120 / 0.45)); }
  .ball { animation: twinkle 4s ease-in-out infinite; } .ball.odd { animation-delay: -2s; }
  @keyframes twinkle { 50% { opacity: 0.55; } }
  .flakes { position: absolute; inset: -160px 0 0; animation: snow 11s linear infinite;
    background: radial-gradient(circle, #fff 2px, transparent 2.500px) 0 0 / 74px 80px, radial-gradient(circle, #fff 1.500px, transparent 2px) 31px 47px / 53px 80px; opacity: 0.9; }
  .flakes.slow { animation-duration: 21s; opacity: 0.5; background-position: 20px 10px, 8px 60px; }
  @keyframes snow { to { transform: translate3d(0, 160px, 0); } }
  .fire { left: 65%; bottom: 20%; width: 84px; }
  .halo { opacity: 0.25; filter: blur(7px); }
  .flame { transform-origin: 45px 82px; animation: flicker 1.700s ease-in-out infinite; }
  @keyframes flicker { 30% { transform: scale(0.96, 1.06); } 65% { transform: scale(1.04, 0.95); } }
  .face { fill: #4a2008; } .lit .face { fill: #ffe08a; } .lit { filter: drop-shadow(0 0 9px rgb(255 160 60 / 0.6)); }
  .bat { position: absolute; fill: #1b1526; opacity: 0.8; animation: hover 7s ease-in-out infinite; } .bat:nth-of-type(odd) { animation-delay: -3s; }
  @keyframes hover { 50% { transform: translate(10px, -7px); } }
  .bow { position: absolute; inset: 0 0 36%; width: 100%; height: 64%; opacity: 0.75; }
  .bunting { position: absolute; inset: 0 0 auto; width: 100%; }
  .flag { position: absolute; border: solid transparent; border-width: 15px 8px 0; transform: translateX(-50%); }
  .bit { position: absolute; top: -10px; width: 8px; height: 5px; border-radius: 1px; animation: bits 8s linear calc(var(--d) * -14s) infinite; }
  @keyframes bits { from { transform: none; } to { transform: translate(18px, 265px) rotate(420deg); } }
  @media (prefers-reduced-motion: reduce) { .season :is(*, .flakes) { animation: none !important; } }
  :global(:root[data-motion='reduced']) .season * { animation: none !important; }
</style>
