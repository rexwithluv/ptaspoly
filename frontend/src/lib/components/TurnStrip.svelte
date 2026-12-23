<script lang="ts">
  /*
   * The turn strip under the header inside a game (proposal A): whose turn it is, in words and with
   * their token, and how long is left. The one place that says «Te toca». On a desktop, a bar that
   * empties as the turn runs out (decoration: the time is already written next to it).
   */
  import { untrack } from 'svelte';
  import { formatDuration, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { reducedMotion } from '$lib/theme.svelte';
  import type { GameBar } from '$lib/gamebar.svelte';
  import BarCash from './BarCash.svelte';
  import Piece from './Piece.svelte';

  /** `cash`: show your money here too (where the strip has room for it) */
  let { bar, cash = false }: { bar: GameBar; cash?: boolean } = $props();
  let now = $state(Date.now());
  const end = $derived(bar.deadline ? new Date(bar.deadline + (bar.deadline.endsWith('Z') ? '' : 'Z')).getTime() : null);
  const remaining = $derived(end === null ? 0 : end - now);
  // every 30 s, and every second in the last two minutes so the seconds count down (#164)
  const fast = $derived(remaining > 0 && remaining < 120_000);
  $effect(() => {
    const id = setInterval(() => (now = Date.now()), fast ? 1000 : 30_000);
    return () => clearInterval(id);
  });
  const left = $derived(end === null || !bar.timeoutMs ? null : Math.max(0, Math.min(1, remaining / bar.timeoutMs)));

  // your turn has just started: light up once (never with «less motion»)
  let lit = $state(false);
  let seen = untrack(() => bar.flash);
  $effect(() => {
    if (bar.flash === seen) return;
    seen = bar.flash;
    if (reducedMotion()) return;
    lit = false;
    requestAnimationFrame(() => (lit = true));
    const id = setTimeout(() => (lit = false), 1600);
    return () => clearTimeout(id);
  });
</script>

<div class="strip" class:mine={bar.mine} class:lit>
  <!-- only whose turn it is gets announced: not the clock, nor the money -->
  <span class="who" role="status" aria-live="polite">
    {#if bar.who}<Piece piece={bar.who.piece} color={bar.who.color} size={24} />{/if}
    <strong>{bar.mine ? t('game.your_turn_named', { name: bar.who?.name ?? '' }) : t('game.turn_of', { name: bar.who?.name ?? '' })}</strong>
  </span>
  {#if cash && bar.cash !== null}<span class="money"><BarCash cash={bar.cash} label /></span>{/if}
  {#if bar.who?.bot}
    <!-- a bot (#250) plays at once: no clock to count down -->
    <span class="time"><Icon name="bot" size="1em" /> <span>{t('bot.playing')}</span></span>
  {:else if end !== null}
    <span class="time" class:urgent={remaining < 3600_000}>
      <Icon name="clock" size="1em" />
      <span>{formatDuration(remaining)}</span>
      {#if left !== null}<span class="bar" aria-hidden="true"><i style="width: {left * 100}%"></i></span>{/if}
    </span>
  {/if}
</div>

<style>
  .strip {
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    /* lined up with the page below (.container, 1140 px wide) */
    padding: 6px max(16px, env(safe-area-inset-right), calc((100% - 1140px) / 2 + 16px)) 6px max(16px, env(safe-area-inset-left), calc((100% - 1140px) / 2 + 16px));
    border-top: 1px solid var(--line); background: var(--surface); color: var(--text);
    border-left: 5px solid transparent; transition: background-color 0.3s;
  }
  /* your turn: a tinted strip with a solid edge; the words change too, so it never relies on colour */
  .strip.mine { background: color-mix(in oklab, var(--accent) 16%, var(--surface)); border-left-color: var(--accent); }
  .strip.lit { animation: lit 1.5s ease-out; }
  @keyframes lit { 0%, 40% { background: color-mix(in oklab, var(--accent) 45%, var(--surface)); } }
  .who { display: flex; align-items: center; gap: 8px; min-width: 0; }
  .money { margin-left: auto; margin-right: 6px; }
  .who strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .time { display: flex; align-items: center; gap: 6px; font-size: 0.85rem; color: var(--muted); white-space: nowrap; font-family: var(--f-num); }
  .time.urgent { color: var(--wine, var(--bad)); font-weight: 800; }
  .bar { display: none; width: 120px; height: 6px; border-radius: 2px; background: var(--surface-2); border: 1px solid var(--line); overflow: hidden; }
  .bar i { display: block; height: 100%; background: currentColor; }
  @media (min-width: 900px) { .bar { display: block; } }
</style>
