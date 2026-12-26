<script lang="ts">
  /*
   * The podium of a finished game (v3), in the square on the night of the festa: strings of lights, bunting in
   * the players' colours and confetti. At the BoyBerry, on its stage: the curtain, the mirror ball and the neon. For a screen reader it is the ordered list of who came first, second, third.
   */
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { ptas } from '$lib/money';
  import type { Game, Standings } from '$lib/types';
  import { BOYBERRY_WORD } from '$lib/icons/boyberry-word';
  import Piece from './Piece.svelte';

  let { rows, colors, stage = false }: {
    rows: (Standings['rows'][number] & { p: Game['participants'][number] })[]; colors: string[];
    /** the BoyBerry's stage instead of the square */
    stage?: boolean;
  } = $props();

  const three = $derived(rows.slice(0, 3));
  // a wire that hangs between two poles: [x, y] in a box of 100 × 24, and what hangs from it
  const hang = (n: number, sag: number, top: number) => Array.from({ length: n }, (_, i) => { const x = (i + 0.5) / n; return [x * 100, top + sag * 4 * x * (1 - x)]; });
  const flags = hang(13, 13, 5);
  const bulbs = hang(9, 15, 24);
  const wire = (sag: number, top: number) => `M0 ${top}Q50 ${top + sag * 2} 100 ${top}`;
  // the same scatter every time: it is a drawing, not chance
  const bits = Array.from({ length: 26 }, (_, i) => ({ x: (i * 37 + 11) % 100, y: (i * 53 + 7) % 70, r: (i * 71) % 180, c: i }));
</script>

<div class="podium" class:stage style="--n: {three.length}">
  <div class="scene" aria-hidden="true">
    {#if stage}
      <div class="strips">{#each { length: 24 } as _, i (i)}<i></i>{/each}</div>
      <i class="beam a"></i><i class="beam b"></i>
      <svg class="ball" viewBox="0 0 118 178"><path d="M59 0v68" stroke="#03b4d9" stroke-width="3" /><circle cx="59" cy="118" r="50" fill="#03b4d9" /><g fill="none" stroke="#fffaf0" stroke-width="3"><circle cx="59" cy="118" r="50" /><ellipse cx="59" cy="118" rx="17" ry="50" /><ellipse cx="59" cy="118" rx="36" ry="50" /><path d="M9 118h100M17 92h84M17 144h84" /></g></svg>
      {#each [0, 1] as side (side)}<svg class="word w{side}" viewBox="17.65 -738 2634.09 972"><path d={BOYBERRY_WORD} /></svg>{/each}
    {:else}
    {#each [['house', 44, 5], ['house', 58, 20], ['church', 200, 50], ['house', 62, 80], ['house', 44, 95]] as [icon, size, x] (x)}<span class="building" style="left: {x}%"><Icon name={icon as string} size="{size}px" /></span>{/each}
    <div class="strings">
    <svg class="wires" viewBox="0 0 100 60" preserveAspectRatio="none"><path d={wire(13, 5)} /><path d={wire(15, 24)} /></svg>
    {#each flags as [x, y], i (i)}<i class="flag" style="left: {x}%; top: {y / 0.6}%; --c: {colors[i % colors.length]}"></i>{/each}
    {#each bulbs as [x, y], i (i)}<i class="bulb" style="left: {x}%; top: {y / 0.6}%; --i: {i}"></i>{/each}
    </div>
    {/if}
    {#each bits as b (b.c)}<i class="bit" style="left: {b.x}%; top: {b.y}%; --r: {b.r}deg; --c: {colors[b.c % colors.length]}; --i: {b.c}"></i>{/each}
  </div>
  <ol>
    {#each three as r, i (r.participant_id)}
      <li class="at{i + 1}">
        <span class="token">
          {#if i === 0}<span class="crown" aria-hidden="true"><Icon name="crown" size="34px" /></span>{/if}
          <Piece piece={r.p.piece} color={r.p.color} size={i === 0 ? 66 : 48} ring />
        </span>
        <span class="name">{r.p.name}{#if r.p.is_me}{` (${t('common.you')})`}{/if}</span>
        <span class="step">
          <span class="place" aria-hidden="true">{r.place}</span>
          <span class="left num">{r.out ? t(r.out === 'resigned' ? 'game.left' : 'game.bankrupt') : ptas(r.worth)}</span>
        </span>
      </li>
    {/each}
  </ol>
</div>

<style>
  /* like the square of the home, the colours are the night's, not the theme's. Every word stands on its own background */
  .podium { position: relative; isolation: isolate; overflow: hidden; border: 2px solid var(--board-line); border-radius: var(--radius); padding: 104px 10px 0; }
  .scene { position: absolute; inset: 0; z-index: -1; color: #0f1626; background: radial-gradient(60% 46% at 50% 62%, rgb(255 214 120 / 0.42), transparent), linear-gradient(#17213a, #3b4f76 74%, #57536a 74%, #3f3d4d); --sq-bg: #ffd678; }
  /* the stage: the colours of the place, as in the middle of its board (NeonCentre) */
  .stage .scene { background: radial-gradient(70% 60% at 50% 58%, #3a47c4, #1b2260 60%, #141a46); }
  .strips { position: absolute; inset: 0 0 30%; display: flex; opacity: 0.55; mask-image: linear-gradient(#000 55%, transparent); }
  .strips i { flex: 1; background: #fd0274; }
  .strips i:nth-child(even) { background: #a3004a; }
  .strips i:nth-child(n + 8):nth-child(-n + 17) { visibility: hidden; }
  .beam { position: absolute; top: 40px; left: 50%; width: 46%; height: 100%; background: linear-gradient(rgb(192 237 33 / 0.4), transparent 75%); clip-path: polygon(0 0, 6% 0, 100% 100%, 40% 100%); }
  .beam.b { left: auto; right: 50%; background: linear-gradient(rgb(253 2 116 / 0.45), transparent 75%); transform: scaleX(-1); }
  .ball { position: absolute; left: 50%; top: 0; height: 84px; transform: translateX(-50%); }
  .word { position: absolute; top: 20px; width: min(26%, 190px); overflow: visible; filter: drop-shadow(0 0 5px #c0ed21); }
  .word.w0 { left: 5%; transform: rotate(-5deg); } .word.w1 { right: 5%; transform: rotate(5deg); }
  .word path { fill: none; stroke: #c0ed21; stroke-width: 30; stroke-linejoin: round; }
  .stage .step { color: #fffaf0; background: linear-gradient(#03b4d9 0 9px, #0e1338 9px 11px, #2f3a92 11px); }
  .stage .at1 .step { background: linear-gradient(#c0ed21 0 9px, #6d0034 9px 11px, #a3004a 11px); }
  .building { position: absolute; bottom: 26%; transform: translateX(-50%); line-height: 0; opacity: 0.9; }
  .strings { position: absolute; inset: 0 0 auto; height: 130px; }
  .wires { position: absolute; inset: 0; width: 100%; height: 100%; }
  .wires path { fill: none; stroke: #0b1020; stroke-width: 1.5; vector-effect: non-scaling-stroke; }
  .flag, .bulb { position: absolute; }
  .flag { width: 15px; height: 19px; margin-left: -7.5px; background: var(--c); clip-path: polygon(0 0, 100% 0, 50% 100%); }
  .bulb { width: 9px; height: 11px; margin-left: -4.5px; border-radius: 45% 45% 50% 50%; background: #ffe9a8; box-shadow: 0 0 9px 3px rgb(255 214 120 / 0.75); animation: twinkle 3.4s ease-in-out calc(var(--i) * -0.7s) infinite; }
  .bit { position: absolute; width: 6px; height: 10px; border-radius: 1px; background: var(--c); transform: rotate(var(--r)); animation: fall 1.6s cubic-bezier(0.2, 0.6, 0.4, 1) calc(var(--i) * 35ms) backwards; }

  ol { list-style: none; margin: 0 auto; padding: 0; display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); align-items: end; max-width: 420px; }
  li { display: grid; justify-items: center; min-width: 0; text-align: center; }
  /* second, first, third: as they stand, while the list goes in order */
  .at1 { order: 2; } .at2 { order: 1; } .at3 { order: 3; }
  .token { position: relative; line-height: 0; margin-bottom: -4px; }
  .crown { position: absolute; left: 50%; bottom: calc(100% - 9px); transform: translateX(-50%) rotate(-6deg); color: #ffd24a; --icon-fill: #ffd24a; --icon-2: #ffd24a; --icon-sw: 1.8; filter: drop-shadow(0 0 6px rgb(255 214 120 / 0.8)); }
  .name { position: relative; max-width: calc(100% - 6px); padding: 1px 7px; border-radius: 3px; background: var(--surface); color: var(--text); font-weight: 700; line-height: 1.25; overflow-wrap: anywhere; }
  .at1 .name { font-size: 1.1em; }
  .step { width: 100%; box-sizing: border-box; margin-top: 6px; padding: 6px 4px; display: grid; justify-items: center; align-content: start; gap: 2px; color: #2b241a;
    background: linear-gradient(#e9dfca 0 9px, #b9ab8e 9px 11px, #d6c9ad 11px); border: 2px solid #1f1a14; border-bottom: 0; border-radius: 4px 4px 0 0; }
  .step .place { margin-top: 10px; font-family: var(--f-display); font-size: 1.9rem; line-height: 1; }
  .step .left { font-weight: 700; font-size: 0.95rem; line-height: 1.2; }
  .at1 .step { min-height: 124px; color: #fff8ea; background: linear-gradient(#ffd24a 0 9px, #5d0f1c 9px 11px, #8d1a2c 11px); }
  .at1 .step .place { font-size: 2.9rem; }
  .at2 .step { min-height: 94px; margin-right: -2px; }
  .at3 .step { min-height: 74px; margin-left: -2px; }

  @keyframes twinkle { 50% { opacity: 0.55; } }
  @keyframes fall { from { transform: translateY(-220px) rotate(calc(var(--r) + 540deg)); opacity: 0; } }
  @media (prefers-reduced-motion: reduce) { .bulb, .bit { animation: none; } }
  :global(:root[data-motion='reduced']) :is(.bulb, .bit) { animation: none; }
</style>
