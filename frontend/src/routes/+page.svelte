<script lang="ts">
  import { base } from '$app/paths';
  import { onMount } from 'svelte';
  import { APP_NAME } from '$lib/brand';
  import { api } from '$lib/api';
  import Paper from '$lib/components/Paper.svelte';
  import { describeEvent } from '$lib/events';
  import { formatDuration, loc, t } from '$lib/i18n/index.svelte';
  import { narrate } from '$lib/narrator';
  import { session } from '$lib/session.svelte';
  import { turns, type GameRow } from '$lib/turns.svelte';
  import type { Board, GameEvent, Participant } from '$lib/types';

  /*
   * Home (#78): always the summary in sentences, except the first visit of the day, which opens
   * on "O Xornal" (the same news told as a newspaper). Data: GET /me/home + the live games list.
   */
  type Stats = { games: { played: number; active: number; finished: number; won: number }; rent: { total: number; week: number };
    best_square: { name: Record<string, string>; amount: number } | null; on_time_streak: number };
  type HomeGame = { name: string; board: Board; participants: Participant[]; me: string | null };
  type Home = { stats: Stats; highlights: (GameEvent & { game: string })[]; games: Record<string, HomeGame>; paper: boolean };

  let home = $state<Home | null>(null);
  let paperOpen = $state(false);
  let now = $state(Date.now());

  onMount(() => {
    api<Home>('/me/home').then((h) => {
      home = h;
      paperOpen = h.paper && hasNews(h);
    }).catch(() => {});
    const tick = setInterval(() => (now = Date.now()), 60_000);
    return () => clearInterval(tick);
  });

  const hasNews = (h: Home) => h.highlights.length > 0 || h.stats.games.played > 0 || mine.length > 0;
  const deadline = (g: GameRow) => (g.turn_deadline ? new Date(g.turn_deadline.endsWith('Z') ? g.turn_deadline : g.turn_deadline + 'Z').getTime() : Infinity);
  const timeLeft = (g: GameRow) => (g.turn_deadline ? formatDuration(deadline(g) - now) : '');
  /** games where it is your turn, the most urgent first */
  const mine = $derived(turns.games.filter((g) => g.my_turn).sort((a, b) => deadline(a) - deadline(b)));

  /** the last day's news in words: the commentator's line when there is one, else the history sentence */
  const news = $derived(
    (home?.highlights ?? []).flatMap((h) => {
      const g = home!.games[h.game];
      if (!g) return [];
      const text = narrate(h, g.board, g.participants, g.me) ?? describeEvent(h, g.board, g.participants, g.me);
      return text ? [{ game: g.name, text, id: h.game }] : [];
    })
  );
  const plain = $derived(
    (home?.highlights ?? []).flatMap((h) => {
      const g = home!.games[h.game];
      const text = g && describeEvent(h, g.board, g.participants, g.me);
      return text ? [{ game: g.name, text, id: h.game }] : [];
    })
  );
  const figures = $derived.by(() => {
    const s = home?.stats;
    if (!s || !s.games.played) return [];
    const out = [t('stats.games', s.games)];
    if (s.games.finished) out.push(t('stats.wins', s.games));
    out.push(t('stats.rent', s.rent));
    if (s.best_square) out.push(t('stats.best', { name: loc(s.best_square.name), amount: s.best_square.amount }));
    if (s.on_time_streak) out.push(t('stats.streak', { n: s.on_time_streak }));
    return out;
  });

  const greeting = $derived.by(() => {
    const h = new Date(now).getHours();
    const key = h >= 6 && h < 13 ? 'home.morning' : h >= 13 && h < 21 ? 'home.afternoon' : 'home.night';
    return t(key, { name: session.me?.display_name ?? '' });
  });

  function closePaper() {
    paperOpen = false;
    api('/me/paper-seen', { method: 'POST' }).catch(() => {});
    window.scrollTo({ top: 0 });
  }
</script>

<svelte:head><title>{mine.length ? `(${mine.length}) ` : ''}{APP_NAME}</title></svelte:head>

<div class="container home stack">
  {#if paperOpen && home}
    <Paper name={session.me?.display_name ?? ''} urgent={mine[0] ?? null} more={Math.max(0, mine.length - 1)} {timeLeft}
      briefs={news} {figures} onclose={closePaper} />
  {:else}
    <h1>{greeting}</h1>

    <section class="turn card" class:idle={!mine.length} aria-labelledby="home-turn">
      {#if mine.length}
        <h2 id="home-turn">{t('home.your_turn', { n: mine.length })}</h2>
        <ul>
          {#each mine.slice(0, 3) as g, i (g.id)}
            <li>
              <a class="game" class:first={i === 0} href="{base}/games/{g.id}">
                <span><strong>{g.name}</strong>{#if g.turn_deadline}<br /><span class="small">{t('games.time_left', { time: timeLeft(g) })}</span>{/if}</span>
                <span class="go">{t('games.play')}</span>
              </a>
            </li>
          {/each}
        </ul>
      {:else}
        <h2 id="home-turn">{turns.loaded ? t('home.no_turn') : t('common.loading')}</h2>
      {/if}
    </section>

    {#if home}
      <section class="card stack" aria-labelledby="home-stats">
        <h2 id="home-stats" class="label">{t('stats.title')}</h2>
        {#if figures.length}
          {#each figures as f, i (i)}<p class="fact">{f}</p>{/each}
        {:else}
          <p>{t('home.start')}</p>
          <p><a href="{base}/games/public">{t('home.find')}</a></p>
        {/if}
      </section>

      <section class="stack" aria-labelledby="home-latest">
        <h2 id="home-latest" class="label">{t('home.latest')}</h2>
        {#if plain.length}
          <ul class="latest">
            {#each plain.slice(0, 5) as n, i (i)}
              <li><a href="{base}/games/{n.id}">{n.text}</a> <span class="muted small">· {n.game}</span></li>
            {/each}
          </ul>
        {:else}
          <p class="muted">{t('home.nothing_new')}</p>
        {/if}
        {#if hasNews(home)}<button class="link paper-link" onclick={() => (paperOpen = true)}>{t('home.read_paper', { app: APP_NAME })}</button>{/if}
      </section>
    {/if}

    <div class="actions">
      <a class="btn secondary" href="{base}/games/new">{t('games.new')}</a>
      <a class="btn secondary" href="{base}/games">{t('home.all_games')}</a>
    </div>
  {/if}
</div>

<style>
  .home { max-width: 720px; }
  h1 { margin: 0; }
  .label { margin: 0; font-family: var(--f-label, var(--f-heading)); font-size: 0.9rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); }
  .turn { background: var(--primary); color: var(--primary-contrast); display: grid; gap: 8px; }
  .turn.idle { background: var(--surface); color: var(--text); }
  .turn h2 { margin: 0; font-family: var(--f-label, var(--f-heading)); font-size: 0.95rem; letter-spacing: 0.08em; text-transform: uppercase; }
  .turn ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; }
  .turn .game { display: flex; justify-content: space-between; align-items: center; gap: 12px; min-height: 44px; padding: 8px 12px; border-radius: 6px; color: inherit; text-decoration: none; }
  .turn .game.first { background: rgba(0, 0, 0, 0.18); }
  .turn .go { font-family: var(--f-label, var(--f-heading)); font-weight: 700; text-transform: uppercase; }
  .fact { margin: 0; font-size: 1.05rem; line-height: 1.45; }
  .latest { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
  .latest li { background: var(--surface); border: 1px solid var(--line); border-radius: 6px; padding: 8px 10px; }
  .latest a { color: var(--text); text-decoration: none; }
  .paper-link { justify-self: start; }
  .actions { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .actions .btn { text-align: center; }
</style>
