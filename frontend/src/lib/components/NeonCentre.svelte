<script lang="ts">
  import type { Snippet } from 'svelte';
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
    <svg viewBox="17.65 -738 2634.09 972" aria-hidden="true"><path d="M123.5 -718H37.6V0H122.0V-70C143.1 -13 173.2 14 218.4 14C302.7 14 356.9 -97 356.9 -272C356.9 -437 302.0 -546 219.1 -546C177.0 -546 149.8 -522 123.5 -460ZM195.0 -424C240.2 -424 268.1 -364 268.1 -264C268.1 -164 240.2 -101 195.8 -101C147.6 -101 120.5 -159 120.5 -261C120.5 -367 146.8 -424 195.0 -424ZM568.5 -546C463.8 -546 398.3 -438 398.3 -265C398.3 -96 464.6 14 566.3 14C667.9 14 734.2 -96 734.2 -265C734.2 -435 668.7 -546 568.5 -546ZM567.0 -428C617.5 -428 645.3 -370 645.3 -266C645.3 -161 617.5 -104 566.3 -104C515.1 -104 487.2 -161 487.2 -266C487.2 -372 515.1 -428 567.0 -428ZM1087.3 -532H995.5L927.7 -136L856.9 -532H760.5L881.8 22C873.5 87 862.9 102 826.0 102C818.5 102 814.7 102 808.0 100V212C833.6 214 838.1 214 849.4 214C887.8 214 908.1 204 923.2 177C936.7 153 948.8 110 974.4 -9ZM1221.4 -718H1135.5V0H1219.9V-70C1240.9 -13 1271.1 14 1316.2 14C1400.6 14 1454.8 -97 1454.8 -272C1454.8 -437 1399.8 -546 1317.0 -546C1274.8 -546 1247.7 -522 1221.4 -460ZM1292.9 -424C1338.1 -424 1365.9 -364 1365.9 -264C1365.9 -164 1338.1 -101 1293.7 -101C1245.5 -101 1218.4 -159 1218.4 -261C1218.4 -367 1244.7 -424 1292.9 -424ZM1708.6 -157C1700.3 -119 1680.7 -99 1651.3 -99C1604.6 -99 1581.3 -138 1576.0 -227H1801.2V-252C1801.2 -441 1745.5 -546 1645.3 -546C1547.4 -546 1489.4 -442 1489.4 -268C1489.4 -88 1547.4 14 1649.8 14C1686.7 14 1717.6 0 1742.4 -29C1770.3 -60 1783.1 -91 1797.4 -157ZM1578.3 -319C1585.8 -396 1606.1 -431 1644.6 -431C1683.7 -431 1706.3 -394 1712.3 -319ZM1857.7 0H1943.5V-277C1943.5 -363 1969.8 -404 2027.1 -404C2036.9 -404 2041.4 -404 2048.9 -402V-544L2045.1 -545C2036.1 -546 2036.1 -546 2031.6 -546C1989.4 -546 1966.1 -518 1940.5 -437V-532H1857.7ZM2097.9 0H2183.7V-277C2183.7 -363 2210.1 -404 2267.3 -404C2277.1 -404 2281.6 -404 2289.1 -402V-544L2285.4 -545C2276.3 -546 2276.3 -546 2271.8 -546C2229.6 -546 2206.3 -518 2180.7 -437V-532H2097.9ZM2631.7 -532H2539.9L2472.1 -136L2401.3 -532H2304.9L2426.2 22C2417.9 87 2407.3 102 2370.4 102C2362.9 102 2359.1 102 2352.4 100V212C2378.0 214 2382.5 214 2393.8 214C2432.2 214 2452.5 204 2467.6 177C2481.1 153 2493.2 110 2518.8 -9Z" /></svg>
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
