<script lang="ts">
  /*
   * How everybody's worth went, round by round (v3). A line for each player in their colour, ending in their
   * token; moving over it (or the slider, also with the keyboard) says what each one had in that round.
   */
  import { t } from '$lib/i18n/index.svelte';
  import { groupThousands, ptas } from '$lib/money';
  import type { Game, GameStats } from '$lib/types';
  import Piece from './Piece.svelte';

  let { game, worth }: { game: Game; worth: GameStats['worth'] } = $props();

  const H = 210, TOP = 8, FOOT = 22, LEFT = 40, RIGHT = 34;
  let width = $state(320);
  const last = $derived(worth.length - 1);
  let picked = $state<number | null>(null);
  const at = $derived(Math.min(picked ?? last, last));

  /** a round number for the top of the axis, and the lines under it */
  const top = $derived.by(() => {
    const most = Math.max(...worth.flatMap((w) => Object.values(w.worth)), 1);
    const unit = 10 ** Math.floor(Math.log10(most));
    const step = [0.5, 1, 2, 2.5, 5].map((k) => k * unit).find((s) => most / s <= 4) ?? unit * 5;
    return { step, value: Math.ceil(most / step) * step };
  });
  const ticks = $derived(Array.from({ length: Math.round(top.value / top.step) + 1 }, (_, i) => i * top.step));
  const x = (i: number) => LEFT + ((width - LEFT - RIGHT) * i) / Math.max(last, 1);
  const y = (v: number) => TOP + (H - TOP - FOOT) * (1 - Math.max(v, 0) / top.value);

  const lines = $derived(game.participants.flatMap((p) => {
    const points = worth.flatMap((w, i) => (w.worth[p.id] == null ? [] : [{ i, v: w.worth[p.id] }]));
    if (!points.length) return [];
    const end = points[points.length - 1];
    // out of the game: straight down to nothing in the round it happened
    if (end.i < last) points.push({ i: end.i + 1, v: 0 });
    return [{ p, points, out: end.i < last }];
  }));
  /** the tokens at the end of the lines, moved apart when they would cover each other */
  const tokens = $derived.by(() => {
    const list = lines.filter((l) => !l.out).map((l) => ({ l, y: y(l.points[l.points.length - 1].v), to: 0 })).sort((a, b) => a.y - b.y);
    let floor = -Infinity;
    for (const k of list) floor = k.to = Math.max(k.y, floor + 21);
    let ceil = H - FOOT + 2;
    for (const k of [...list].reverse()) ceil = (k.to = Math.min(k.to, ceil)) - 21;
    return list;
  });
  const now = $derived(lines.map((l) => ({ p: l.p, v: worth[at]?.worth[l.p.id] ?? null })).sort((a, b) => (b.v ?? -1) - (a.v ?? -1)));

  function point(e: PointerEvent) {
    const box = (e.currentTarget as Element).getBoundingClientRect();
    picked = Math.max(0, Math.min(last, Math.round(((e.clientX - box.left - LEFT) / (box.width - LEFT - RIGHT)) * last)));
  }
</script>

<div class="chart" bind:clientWidth={width}>
  <svg {width} height={H} viewBox="0 0 {width} {H}" aria-hidden="true" onpointermove={point} onpointerdown={point}>
    {#each ticks as v (v)}
      <line class="grid" x1={LEFT} x2={width - RIGHT} y1={y(v)} y2={y(v)} />
      <text x={LEFT - 6} y={y(v) + 4} text-anchor="end">{groupThousands(v)}</text>
    {/each}
    <line class="cursor" x1={x(at)} x2={x(at)} y1={TOP} y2={H - FOOT} />
    {#each lines as l (l.p.id)}
      {@const d = l.points.map((q, i) => `${i ? 'L' : 'M'}${x(q.i).toFixed(1)} ${y(q.v).toFixed(1)}`).join('')}
      <path class="under" {d} /><path class="line" {d} style="stroke: {l.p.color}" />
    {/each}
    {#each lines.filter((l) => l.out) as l (l.p.id)}
      {@const q = l.points[l.points.length - 1]}
      <g transform="translate({x(q.i) - 9} {y(0) - 9})"><Piece piece={l.p.piece} color={l.p.color} size={18} ring /></g>
    {/each}
    {#each tokens as k (k.l.p.id)}
      {#if Math.abs(k.to - k.y) > 3}<line class="lead" x1={width - RIGHT + 1} x2={width - 25} y1={k.y} y2={k.to} />{/if}
      <g transform="translate({width - 24} {k.to - 11})"><Piece piece={k.l.p.piece} color={k.l.p.color} size={22} ring /></g>
    {/each}
    {#each now as n (n.p.id)}{#if n.v != null}<circle cx={x(at)} cy={y(n.v)} r="4.5" style="fill: {n.p.color}" />{/if}{/each}
    <text x={LEFT} y={H - 5}>{t('gs.round', { n: worth[0].round })}</text>
    <text x={width - RIGHT} y={H - 5} text-anchor="end">{t('gs.round', { n: worth[last].round })}</text>
  </svg>
  <input type="range" min="0" max={last} value={at} oninput={(e) => (picked = e.currentTarget.valueAsNumber)} aria-label={t('gs.pick_round')}
    aria-valuetext="{t('gs.round', { n: worth[at].round })}: {now.map((n) => `${n.p.name}, ${n.v == null ? t('gs.out') : ptas(n.v)}`).join('; ')}" />
  <p class="when"><strong>{t('gs.round', { n: worth[at].round })}</strong></p>
  <ul>
    {#each now as n (n.p.id)}
      <li><i style="background: {n.p.color}"></i><Piece piece={n.p.piece} color={n.p.color} size={22} /><span>{n.p.name}</span><b class="num">{n.v == null ? t('gs.out') : ptas(n.v)}</b></li>
    {/each}
  </ul>
</div>

<style>
  .chart { min-width: 0; }
  svg { display: block; max-width: 100%; touch-action: pan-y; cursor: crosshair; }
  text { fill: var(--muted); font-family: var(--f-num); font-size: 12px; font-variant-numeric: lining-nums tabular-nums; }
  .grid { stroke: var(--line); stroke-width: 1; }
  .cursor { stroke: var(--text); stroke-width: 1.5; opacity: 0.55; }
  /* a dark edge under each line: some players' colours are as light as the paper */
  path { fill: none; stroke-linejoin: round; stroke-linecap: round; }
  .under { stroke: var(--text); stroke-width: 4; opacity: 0.5; }
  .line { stroke-width: 2.5; }
  .lead { stroke: var(--muted); stroke-width: 1; }
  circle { stroke: var(--surface); stroke-width: 2; }
  input { display: block; width: calc(100% - 58px); margin: 2px 0 0 32px; min-height: 32px; accent-color: var(--accent); }
  .when { margin: 6px 0 4px; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 210px), 1fr)); gap: 0 18px; }
  li { display: flex; align-items: center; gap: 8px; padding: 5px 0; border-top: 1px solid var(--line); }
  li i { flex: none; width: 14px; height: 5px; border-radius: 2px; outline: 1px solid color-mix(in srgb, var(--text) 50%, transparent); }
  li span { flex: 1; min-width: 0; overflow-wrap: anywhere; }
</style>
