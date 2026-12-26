<script lang="ts">
  /*
   * The square at the top of the home (v3): your people, with a line that comes from what just
   * happened to them in the game. It changes with the time of day, and some days it drizzles.
   * For a screen reader it is a plain list: «Bea, te espera en Os xoves».
   */
  import { base } from '$app/paths';
  import { drizzles, place, type Home } from '$lib/home';
  import Icon from '$lib/icons/Icon.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { momentOf } from '$lib/moment';
  import { isReis } from '$lib/season';
  import { season } from '$lib/theme.svelte';
  import Piece from './Piece.svelte';
  import PlazaSeason from './PlazaSeason.svelte';

  let { plaza, now }: { plaza: Home['plaza'] | null; now: number } = $props();

  const at = $derived(new Date(now));
  const moment = $derived(momentOf(at));
  const festive = $derived(season());
  const rain = $derived(moment !== 'night' && festive !== 'nadal' && drizzles(at));
  const people = $derived(plaza ? place(plaza.people, at, moment === 'night') : []);
  const BUILDINGS: [string, number, number][] = [['house', 40, 6], ['house', 56, 21], ['church', 118, 48], ['house', 60, 77], ['house', 40, 94]];
</script>

<section class="plaza {moment}" class:rain class:hats={festive === 'nadal'} aria-label={t('home.plaza')}>
  <div class="scene" aria-hidden="true">
    {#each BUILDINGS as [icon, size, x] (x)}<span class="building" style="left: {x}%"><Icon name={icon} size="{size}px" /></span>{/each}
    {#each [30, 67] as x (x)}<span class="lamp" style="left: {x}%"><Icon name="lamp" size="60px" /></span>{/each}
    {#if festive}<PlazaSeason season={festive} night={moment === 'night'} />{/if}
    {#if rain}<span class="drops"></span>{/if}
  </div>
  {#if people.length}
    <ul>
      {#each people as p, i (p.id)}
        <li class:walks={p.walks} class:third={i === 2} style="left: {p.x}%; top: {p.y}%; --x: {p.x}; --s: {p.size}px; --i: {i}">
          {#if p.line}<span class="bubble" aria-hidden="true">{p.line}</span>{/if}
          <a href={p.friend ? `${base}/friends/${p.id}` : `${base}/games/${(p.waits ?? p.shared)?.id}`}>
            <span class="token" aria-hidden="true"><Piece piece={p.piece} color={p.color} size={p.size} ring />{#if festive === 'nadal'}{#if isReis(at)}<span class="crown"><Icon name="crown" size="{p.size * 0.62}px" /></span>{:else}<svg class="hat" width={p.size * 0.86} viewBox="0 0 60 40"><path d="M8 32Q10 6 34 5q14 0 19 17l-5 2q-4-7-9-7 5 6 6 15z" fill="#c22f2a" stroke="#1f1a14" stroke-width="2" /><rect x="4" y="28" width="44" height="10" rx="5" fill="#fffaf0" stroke="#1f1a14" stroke-width="2" /><circle cx="52" cy="25" r="6" fill="#fffaf0" stroke="#1f1a14" stroke-width="2" /></svg>{/if}{/if}</span>
            <b>{p.name}</b><span class="for-reader">{p.waits ? t('home.plaza.waits', { game: p.waits.name }) : p.line ? `: «${p.line}»` : ''}</span>
          </a>
        </li>
      {/each}
    </ul>
    {#if plaza?.more}<a class="more" href="{base}/friends">{t('home.plaza.more', { n: plaza.more })}</a>{/if}
  {:else if plaza}
    <a class="btn invite" href="{base}/friends#anadir"><Icon name="people" />{t('home.plaza.empty')}</a>
  {/if}
</section>

<style>
  /* the colours are the hour's, not the theme's: it is a picture. Words and tokens stand on their own background */
  .plaza { position: relative; height: 250px; overflow: hidden; border: 2px solid var(--board-line); border-radius: var(--radius); isolation: isolate; container-type: inline-size; }
  .scene { position: absolute; inset: 0; z-index: -1; color: #4b3a2a; background: linear-gradient(#e6ae80, #f3dfb4 64%, #d3bf8f 64%, #c6b07d); --sq-bg: #ecd3a6; }
  .morning .scene { background: linear-gradient(#a9cfe0, #e6efe6 64%, #d9cda6 64%, #cbbb8b); --sq-bg: #dfeae4; }
  .rain .scene { background: linear-gradient(#8d9aa3, #bcc5c6 64%, #a5a493 64%, #94937f); --sq-bg: #b9c2c3; }
  .night .scene { color: #0f1626; background: linear-gradient(#1b2740, #3b4f76 64%, #4a4a58 64%, #3a3a48); --sq-bg: #ffd678; }
  /* in the dark theme the day comes in softer */
  :global(:root[data-mode='dark']) .plaza:not(.night) .scene { filter: brightness(0.72); }

  .building, .lamp { position: absolute; transform: translateX(-50%); line-height: 0; }
  .building { bottom: 35%; opacity: 0.7; }
  .night .building { opacity: 0.95; }
  .lamp { bottom: 20%; --icon-fill: #e8cf96; --icon-2: #a3192d; --icon-sw: 1.7; }
  .night .lamp { --icon-fill: #ffd678; --icon-2: #ffd678; }
  .night .lamp::before { content: ''; position: absolute; left: 50%; top: -30%; width: 120px; height: 150px; background: radial-gradient(closest-side, rgb(255 214 120 / 0.5), transparent); transform: translateX(-32%); animation: glow 5s ease-in-out infinite; }
  .lamp :global(svg) { position: relative; }
  .drops { position: absolute; inset: 0; background: repeating-linear-gradient(105deg, transparent 0 11px, rgb(255 255 255 / 0.35) 11px 12px); }

  ul { list-style: none; margin: 0; padding: 0; }
  li { position: absolute; transform: translate(-50%, calc(var(--s) / -2)); }
  li a { display: grid; justify-items: center; color: inherit; text-decoration: none; border-radius: var(--radius-sm); }
  .token { position: relative; line-height: 0; animation: sway 6s ease-in-out calc(var(--i) * -1.3s) infinite; }
  .hat { position: absolute; left: 50%; bottom: calc(100% - 22%); transform: translateX(-46%) rotate(-7deg); height: auto; overflow: visible; }
  .crown { position: absolute; left: 50%; bottom: 84%; transform: translateX(-50%) rotate(-6deg); color: #ffd24a; --icon-sw: 2; filter: drop-shadow(0 1px 0 #1f1a14) drop-shadow(0 -1px 0 #1f1a14); }
  li a::before { content: ''; position: absolute; top: calc(var(--s) - 5px); width: calc(var(--s) * 0.8); height: 9px; border-radius: 50%; background: rgb(0 0 0 / 0.28); }
  li b { position: relative; margin-top: 3px; max-width: 5.6rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 0.82rem; line-height: 1.25; padding: 1px 6px; border-radius: 3px; background: var(--surface); color: var(--text); }
  li a:hover b { text-decoration: underline; }
  .bubble { position: absolute; z-index: 1; bottom: calc(100% + 9px); left: 50%; width: max-content;
    /* the nearer to a side, the more it leans to the other: it never goes out of the picture */
    transform: translateX(calc(var(--x) * -1%)); pointer-events: none;
    background: var(--surface); color: var(--text); border: 2px solid var(--text); border-radius: 8px; padding: 5px 9px; font-size: 0.92rem; line-height: 1.2; }
  .hats .bubble { bottom: calc(100% + 22px); }
  .bubble::after { content: ''; position: absolute; left: clamp(6px, calc(var(--x) * 1% - 6px), calc(100% - 18px)); bottom: -7px; width: 10px; height: 10px; background: inherit; border: solid var(--text); border-width: 0 2px 2px 0; transform: rotate(45deg); }
  .more { position: absolute; right: 10px; bottom: 10px; padding: 5px 10px; font-size: 0.92rem; font-weight: 700; text-decoration: none;
    background: var(--surface); color: var(--text); border: 1.5px solid var(--text); border-radius: var(--radius-sm); }
  /* on a phone three at once would talk over each other, and the bottom corner is taken */
  @container (max-width: 480px) { .third .bubble { display: none; } .more { top: 10px; bottom: auto; } }
  .invite { position: absolute; left: 50%; top: 58%; transform: translate(-50%, -50%); white-space: nowrap; }
  .invite:active { transform: translate(-50%, -50%) scale(0.97); }

  /* now and then one of them takes a stroll */
  .walks { animation: stroll 50s ease-in-out infinite; }
  .walks:is(:hover, :focus-within) { animation-play-state: paused; }
  @keyframes sway { 50% { transform: translateY(-3px); } }
  @keyframes stroll { 0%, 55%, 100% { margin-left: 0; } 68%, 84% { margin-left: -11cqw; } }
  @keyframes glow { 50% { opacity: 0.6; } }
  @media (prefers-reduced-motion: reduce) { .token, .walks, .lamp::before { animation: none !important; } }
  :global(:root[data-motion='reduced']) :is(.token, .walks, .lamp::before) { animation: none !important; }

  .for-reader { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
