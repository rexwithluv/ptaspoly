<script lang="ts">
  import { base } from '$app/paths';
  import { onMount } from 'svelte';
  import { APP_NAME } from '$lib/brand';
  import { api } from '$lib/api';
  import Icon from '$lib/icons/Icon.svelte';
  import AlmostCard from '$lib/components/AlmostCard.svelte';
  import Plaza from '$lib/components/Plaza.svelte';
  import PracticeCard from '$lib/components/PracticeCard.svelte';
  import VerifyNotice from '$lib/components/VerifyNotice.svelte';
  import Xornal from '$lib/components/Xornal.svelte';
  import type { Home } from '$lib/home';
  import { t, timeLeft as leftText } from '$lib/i18n/index.svelte';
  import { momentLine, momentOf } from '$lib/moment';
  import { session } from '$lib/session.svelte';
  import { turns, waitsForYou, type GameRow } from '$lib/turns.svelte';

  /*
   * Home (v3): your people in the square, your turns and "O Xornal", the news of your games and of
   * your friends. Data: GET /me/plaza, asked again when your turns change, and the live games list.
   */
  let home = $state<Home | null>(null);
  let now = $state(Date.now());

  onMount(() => {
    const tick = setInterval(() => (now = Date.now()), 60_000);
    return () => clearInterval(tick);
  });

  const deadline = (g: GameRow) => (g.turn_deadline ? new Date(g.turn_deadline.endsWith('Z') ? g.turn_deadline : g.turn_deadline + 'Z').getTime() : Infinity);
  const timeLeft = (g: GameRow) => (g.turn_deadline ? leftText(deadline(g) - now) : '');
  /** games where it is your turn, the most urgent first */
  const mine = $derived(turns.games.filter(waitsForYou).sort((a, b) => deadline(a) - deadline(b)));

  /** the rooms you are in, waiting for them to start: when nothing else calls you */
  const rooms = $derived(turns.games.filter((g) => g.status === 'lobby').slice(0, 3));

  /** the practice game under way; it is offered until you have played a real one */
  const practice = $derived(turns.games.find((g) => g.practice && g.status === 'active')?.id ?? null);

  /** somebody who has not played yet: their first game goes before the rest (and the practice, unless put off) */
  const fresh = $derived(!!home && !home.started && turns.loaded && !turns.games.length);
  let putOff = $state(false);
  onMount(() => { try { putOff = localStorage.getItem('ptaspoly.practice') === 'later'; } catch { /* ignore */ } });

  // who waits for you and the news go with the turns: a move somewhere, and they are asked again
  const moves = $derived(turns.games.map((g) => `${g.id}:${g.turn_number}:${g.status}`).join());
  $effect(() => {
    if (!turns.loaded) return;
    void moves;
    api<Home>('/me/plaza').then((h) => (home = h)).catch(() => {});
  });

  /** less than three hours left: said in words and with an icon, not only in colour */
  const isUrgent = (g: GameRow) => deadline(g) - now < 3 * 3600_000;
  const thumb = (g: GameRow) => {
    const c = (g.board_colors ?? []).filter(Boolean);
    const pick = [c[0], c[2] ?? c[1], c[4] ?? c[0], c[6] ?? c[3]].map((x) => x ?? 'var(--line)');
    return `conic-gradient(${pick[0]} 0 25%, ${pick[1]} 0 50%, ${pick[2]} 0 75%, ${pick[3]} 0)`;
  };
  const greeting = $derived(t(`home.${momentOf(new Date(now))}`, { name: session.me?.display_name ?? '' }));
  /** a day without news still has a line of its own */
  const quiet = $derived(home?.started
    ? `${t('home.nothing_new')} ${t(momentLine(new Date(now), String(session.me?.id ?? '')))}`
    : t('home.start', { g: session.me?.address }));
</script>

<svelte:head><title>{mine.length ? `(${mine.length}) ` : ''}{APP_NAME}</title></svelte:head>

<div class="container home" class:one={fresh && !home?.almost.length}>
  <h1 class="for-reader">{greeting}</h1>
  <Plaza plaza={home?.plaza ?? null} {now} />

  <!-- a game waiting for you goes before anything else -->
  {#snippet learning()}
    {#if practice || (home && !home.started)}<div class="learn"><PracticeCard going={practice} quiet={putOff && !practice} /></div>{/if}
  {/snippet}
  {#snippet starting()}
    <VerifyNotice />
    {@render learning()}
  {/snippet}
  {#snippet ways()}
    <a class="btn" class:secondary={!fresh || !putOff} href="{base}/games/new"><Icon name="dice" />{t('games.new')}</a>
    <a class="btn secondary" href="{base}/games/public"><Icon name="people" />{t('home.tile.find')}</a>
  {/snippet}

  <div class="cols">
    {#if fresh}{#if !putOff}{@render learning()}{/if}
    {:else if !mine.length}{@render starting()}{/if}
    <section class="turn card" aria-labelledby="home-turn">
      {#if fresh}
        <h2 id="home-turn">{t('home.first')}</h2>
        <p>{t('home.first_text', { g: session.me?.address })}</p>
        <div class="start">{@render ways()}</div>
      {:else if mine.length}
        <h2 id="home-turn">{t('home.your_turn', { n: mine.length })}</h2>
        <ul>
          {#each mine.slice(0, 3) as g, i (g.id)}
            <li>
              <a class="game" class:first={i === 0} class:urgent={isUrgent(g)} href="{base}/games/{g.id}">
                {#if i === 0}<span class="thumb big" aria-hidden="true" style="background: {thumb(g)}"><span class="paper">{#if g.board_emblem}<Icon name={g.board_emblem} />{/if}</span></span>{/if}
                <span class="info">
                  <strong>{g.name}</strong>
                  {#if i === 0 && g.my_cash != null && g.my_rank}<span class="small muted">{t('games.standing', { cash: g.my_cash, rank: g.my_rank, of: g.players_in, g: session.me?.address })}</span>{/if}
                  {#if g.turn_deadline}
                    <span class="small left">{#if isUrgent(g)}<Icon name="alert" size="1em" /> {t('home.urgent')}{' · '}{:else}<Icon name="clock" size="1em" /> {/if}{timeLeft(g)}</span>
                  {/if}
                </span>
                {#if i === 0}<span class="btn play"><Icon name="dice" />{t('games.play')}</span>{:else}<Icon name="next" />{/if}
              </a>
            </li>
          {/each}
        </ul>
        {#if mine.length > 3}<a class="btn secondary" href="{base}/games">{t('home.all_games')}</a>{/if}
      {:else}
        <h2 id="home-turn">{turns.loaded ? t('home.no_turn') : t('common.loading')}</h2>
        {#if rooms.length}
          <ul>
            {#each rooms as g (g.id)}
              <li><a class="game" href="{base}/games/{g.id}"><span class="info"><strong>{g.name}</strong><span class="small muted">{t('lobby.title')} · {g.players.join(', ')}</span></span><Icon name="next" /></a></li>
            {/each}
          </ul>
        {/if}
      {/if}
    </section>
    {#if fresh}<VerifyNotice />{#if putOff}{@render learning()}{/if}
    {:else if mine.length}{@render starting()}{/if}

    <div class="side">
      {#if !fresh}<nav class="start" aria-label={t('home.begin')}>{@render ways()}</nav>{/if}
      {#if home?.almost.length}<div class="almost"><AlmostCard almost={home.almost} link /></div>{/if}
    </div>

    {#if home && (!fresh || home.news.length)}<div class="paper-side"><Xornal bind:news={home.news} {now} {quiet} /></div>{/if}
  </div>
</div>

<style>
  .home { max-width: 760px; display: grid; gap: 16px; }
  .cols { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; align-items: start; }
  .cols > * { min-width: 0; margin: 0; }
  .start { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  .side { order: 3; }
  .almost { display: none; } /* a phone has it on the profile */
  .start a { text-align: center; padding-inline: 6px; }
  @media (min-width: 900px) {
    .home { max-width: 1080px; }
    .cols { grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr); }
    .side { order: 0; grid-row: 1 / span 4; grid-column: 2; display: grid; gap: 16px; }
    .almost { display: block; }
    .cols > :global(*) { grid-column: 1; }
    .cols > .side { grid-column: 2; }
    .home.one { max-width: 760px; }
    .one .cols { grid-template-columns: minmax(0, 1fr); }
    .one .side { display: none; }
  }

  /* your turns: the most urgent one big, with its little board */
  .turn { display: grid; gap: 8px; }
  .turn h2 { margin: 0; font-size: 1.15rem; }
  .turn p { margin: 0; }
  @media (max-width: 479px) { .turn .start { grid-template-columns: minmax(0, 1fr); } }
  .turn ul { list-style: none; margin: 0; padding: 0; }
  .turn li + li { border-top: 1px solid var(--line); }
  .turn .game { display: flex; align-items: center; gap: 12px; min-height: 48px; padding: 8px 0; border-radius: var(--radius-sm); color: var(--text); text-decoration: none; }
  .turn .game.first { padding: 4px 0 8px; }
  .turn .info { flex: 1; min-width: 0; display: grid; gap: 2px; }
  .turn .info strong { font-size: 1.05rem; overflow-wrap: anywhere; }
  .turn .left { display: inline-flex; align-items: center; gap: 4px; }
  .turn .urgent .left { color: var(--bad); font-weight: 700; }
  .turn .game.first { flex-wrap: wrap; }
  .turn .play { flex: 1 1 100%; justify-content: center; pointer-events: none; }
  .thumb { flex: none; position: relative; width: 40px; height: 40px; border: 2px solid var(--board-line); }
  .thumb.big { width: 60px; height: 60px; }
  .thumb > span { position: absolute; inset: 7px; background: var(--center-bg, var(--surface-2)); border: 1.5px solid var(--board-line); display: grid; place-items: center; }
  .thumb.big > span { inset: 10px; }

  .for-reader { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
