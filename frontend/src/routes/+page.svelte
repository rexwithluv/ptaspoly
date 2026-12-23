<script lang="ts">
  import { base } from '$app/paths';
  import { onMount } from 'svelte';
  import { APP_NAME } from '$lib/brand';
  import { api } from '$lib/api';
  import Icon from '$lib/icons/Icon.svelte';
  import Paper from '$lib/components/Paper.svelte';
  import { momentLine, momentOf, SKYLINE } from '$lib/moment';
  import { ptas } from '$lib/money';
  import { describeEvent } from '$lib/events';
  import { formatDuration, i18n, loc, t, timeLeft as leftText } from '$lib/i18n/index.svelte';
  import { narrate } from '$lib/narrator';
  import { session } from '$lib/session.svelte';
  import { turns, waitsForYou, type GameRow } from '$lib/turns.svelte';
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
  const timeLeft = (g: GameRow) => (g.turn_deadline ? leftText(deadline(g) - now) : '');
  /** for the headline, which already says «quedan»: the time alone, and never less than «< 1 min» */
  const timeAlone = (g: GameRow) => (g.turn_deadline ? formatDuration(Math.max(1, deadline(g) - now), { seconds: false }) : '');
  /** games where it is your turn, the most urgent first */
  const mine = $derived(turns.games.filter(waitsForYou).sort((a, b) => deadline(a) - deadline(b)));

  /** the last day's news in words: the commentator's line when there is one, else the history sentence */
  const news = $derived(
    (home?.highlights ?? []).flatMap((h) => {
      const g = home!.games[h.game];
      if (!g) return [];
      const text = narrate(h, g.board, g.participants, g.me) ?? describeEvent(h, g.board, g.participants, g.me);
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

  /** the home's scene: the time of day where you are, and its line */
  const moment = $derived(momentOf(new Date(now)));
  const today = $derived(new Intl.DateTimeFormat(i18n.locale === 'gl' ? 'gl-ES' : 'es-ES', { weekday: 'long', day: 'numeric', month: 'long' }).format(new Date(now)));
  /** the moment's line, and after it the freshest news (your turns are just below, in their card) */
  const sceneLine = $derived([t(momentLine(new Date(now), String(session.me?.id ?? ''))), news[0]?.text].filter(Boolean).join(' '));
  /** less than three hours left: said in words and with an icon, not only in colour */
  const isUrgent = (g: GameRow) => deadline(g) - now < 3 * 3600_000;
  const thumb = (g: GameRow) => {
    const c = (g.board_colors ?? []).filter(Boolean);
    const pick = [c[0], c[2] ?? c[1], c[4] ?? c[0], c[6] ?? c[3]].map((x) => x ?? 'var(--line)');
    return `conic-gradient(${pick[0]} 0 25%, ${pick[1]} 0 50%, ${pick[2]} 0 75%, ${pick[3]} 0)`;
  };
  const KIND_ICON: Record<string, string> = { auction_won: 'gavel', trade_executed: 'swap', bankrupt: 'broke', resigned: 'broke', game_finished: 'trophy', built: 'house', group_built: 'house', paid: 'coins' };
  const latest = $derived(
    (home?.highlights ?? []).slice(0, 5).flatMap((h) => {
      const g = home!.games[h.game];
      const text = g && describeEvent(h, g.board, g.participants, g.me);
      if (!text) return [];
      const at = h.at ? new Date(h.at.endsWith('Z') ? h.at : h.at + 'Z').getTime() : NaN;
      return [{ game: g.name, text, id: h.game, icon: KIND_ICON[h.kind] ?? 'list', ago: Number.isNaN(at) ? '' : t('home.ago', { h: Math.floor((now - at) / 3600_000) }) }];
    })
  );
  /** your numbers as tiles: a big figure and what it is */
  const tiles = $derived.by(() => {
    const s = home?.stats;
    if (!s || !s.games.played) return [];
    const out: { icon: string; big: string; small: string }[] = [];
    if (s.rent.total) out.push({ icon: 'coins', big: ptas(s.rent.week || s.rent.total), small: t(s.rent.week ? 'stats.tile.rent_week' : 'stats.tile.rent_total') });
    out.push(s.games.finished
      ? { icon: 'trophy', big: `${s.games.won} / ${s.games.finished}`, small: t('stats.tile.won') }
      : { icon: 'dice', big: String(s.games.played), small: t('stats.tile.played', { n: s.games.played }) });
    if (s.best_square) out.push({ icon: 'star', big: loc(s.best_square.name), small: t('stats.tile.best', { amount: s.best_square.amount }) });
    if (s.on_time_streak) out.push({ icon: 'clock', big: String(s.on_time_streak), small: t('stats.tile.streak', { n: s.on_time_streak }) });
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
    <Paper name={session.me?.display_name ?? ''} urgent={mine[0] ?? null} more={Math.max(0, mine.length - 1)} timeLeft={timeAlone}
      briefs={news} {figures} onclose={closePaper} />
  {:else}
    <header class="scene {moment}" aria-labelledby="home-hello">
      <span class="skyline" aria-hidden="true">{#each SKYLINE[moment] as icon, i (i)}<Icon name={icon} size={i % 2 ? '58px' : '40px'} />{/each}</span>
      <span class="date">{today}</span>
      <h1 id="home-hello">{greeting}</h1>
      <p class="line">{sceneLine}</p>
    </header>

    <section class="turn card" class:idle={!mine.length} aria-labelledby="home-turn">
      {#if mine.length}
        <h2 id="home-turn">{t('home.your_turn', { n: mine.length })}</h2>
        <ul>
          {#each mine.slice(0, 3) as g, i (g.id)}
            <li>
              <a class="game" class:first={i === 0} class:urgent={isUrgent(g)} href="{base}/games/{g.id}">
                <span class="thumb" class:big={i === 0} aria-hidden="true" style="background: {thumb(g)}"><span class="paper">{#if g.board_emblem}<Icon name={g.board_emblem} />{/if}</span></span>
                <span class="info">
                  <strong>{g.name}</strong>
                  {#if g.my_cash != null && g.my_rank}<span class="small muted">{t('games.standing', { cash: g.my_cash, rank: g.my_rank, of: g.players_in, g: session.me?.address })}</span>{/if}
                  {#if g.turn_deadline}
                    <span class="small left">{#if isUrgent(g)}<Icon name="alert" size="1em" /> {t('home.urgent')}{' · '}{:else}<Icon name="clock" size="1em" /> {/if}{timeLeft(g)}</span>
                  {/if}
                </span>
                {#if i === 0}<span class="btn play"><Icon name="dice" />{t('games.play')}</span>{:else}<Icon name="next" />{/if}
              </a>
            </li>
          {/each}
        </ul>
      {:else}
        <h2 id="home-turn">{turns.loaded ? t('home.no_turn') : t('common.loading')}</h2>
      {/if}
    </section>

    {#if home}
      <div class="pair">
        <section class="stack" aria-labelledby="home-latest">
          <h2 id="home-latest" class="label">{t('home.latest')}</h2>
          {#if latest.length}
            <ol class="timeline">
              {#each latest as n, i (i)}
                <li>
                  <span class="dot" aria-hidden="true"><Icon name={n.icon} size="1em" /></span>
                  <a href="{base}/games/{n.id}">{n.text}</a>
                  <span class="small muted">{n.game}{#if n.ago}{' · '}{n.ago}{/if}</span>
                </li>
              {/each}
            </ol>
          {:else}
            <p class="muted">{t('home.nothing_new')}</p>
          {/if}
          {#if hasNews(home)}<button class="secondary paper-link" onclick={() => (paperOpen = true)}><Icon name="book" />{t('home.read_paper', { app: APP_NAME })}</button>{/if}
        </section>

        <section class="stack" aria-labelledby="home-stats">
          <h2 id="home-stats" class="label">{t('stats.title')}</h2>
          {#if tiles.length}
            <ul class="tiles">
              {#each tiles as tile (tile.icon)}
                <li class="card tile"><Icon name={tile.icon} size="1.4em" /><b class="num">{tile.big}</b><span class="small muted">{tile.small}</span></li>
              {/each}
            </ul>
          {:else}
            <p>{t('home.start', { g: session.me?.address })}</p>
          {/if}
        </section>
      </div>
    {/if}

    <nav class="shortcuts" aria-label={t('home.tiles')}>
      <a class="card" href="{base}/games/new"><Icon name="dice" size="1.8em" />{t('games.new')}</a>
      <a class="card" href="{base}/games/public"><Icon name="people" size="1.8em" />{t('home.tile.find')}</a>
      <a class="card" href="{base}/friends"><Icon name="chat" size="1.8em" />{t('nav.friends')}</a>
      <a class="card" href="{base}/help"><Icon name="book" size="1.8em" />{t('nav.help')}</a>
    </nav>
  {/if}
</div>

<style>
  .home { max-width: 760px; }
  .label { margin: 0; font-family: var(--f-label, var(--f-heading)); font-size: 0.9rem; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); }

  /* the scene: the time of day, with a skyline at its foot */
  .scene {
    position: relative; overflow: hidden; display: grid; gap: 4px; padding: 18px 16px 16px;
    border: 2px solid var(--board-line); border-radius: var(--board-radius, 6px); box-shadow: 3px 3px 0 var(--board-line);
    background: linear-gradient(180deg, var(--surface-2), var(--surface)); color: var(--text);
  }
  .scene.night { background: linear-gradient(180deg, #1b2740, #33476b); color: #f5ecd7; }
  .scene > :not(.skyline) { position: relative; max-width: 34ch; }
  /* the skyline sits under the words, never behind them */
  .scene { padding-bottom: 58px; }
  @media (min-width: 700px) { .scene { padding-bottom: 18px; } .scene > :not(.skyline) { max-width: 56ch; } }
  .scene h1 { margin: 0; font-size: 1.9rem; color: inherit; }
  .scene .date { font-family: var(--f-label, var(--f-heading)); font-size: 0.8rem; letter-spacing: 0.06em; text-transform: uppercase; opacity: 0.85; }
  .scene .line { margin: 0; font-size: 1.02rem; line-height: 1.45; }
  .skyline { position: absolute; right: 10px; bottom: -6px; display: flex; gap: 10px; align-items: flex-end; opacity: 0.22; pointer-events: none; }
  .scene.night .skyline { opacity: 0.38; }
  /* at night the farolas breathe, unless animations are reduced */
  .scene.night .skyline :global(svg:nth-child(2)), .scene.night .skyline :global(svg:nth-child(4)) { animation: glow 4s ease-in-out infinite; }
  @keyframes glow { 50% { opacity: 0.45; } }
  @media (prefers-reduced-motion: reduce) { .scene .skyline :global(svg) { animation: none !important; } }
  :global(:root[data-motion='reduced']) .scene .skyline :global(svg) { animation: none !important; }

  /* your turns: the most urgent one big, with its little board */
  .turn { display: grid; gap: 8px; }
  .turn h2 { margin: 0; font-size: 1.15rem; }
  .turn ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; }
  .turn .game { display: flex; align-items: center; gap: 12px; min-height: 48px; padding: 8px 10px; border-radius: 6px; color: var(--text); text-decoration: none; }
  .turn .game.first { background: var(--surface-2); border: 2px solid var(--accent); padding: 12px; }
  .turn .info { flex: 1; min-width: 0; display: grid; gap: 2px; }
  .turn .info strong { font-size: 1.05rem; overflow-wrap: anywhere; }
  .turn .left { display: inline-flex; align-items: center; gap: 4px; }
  .turn .urgent .left { color: var(--bad); font-weight: 700; }
  .turn .play { flex: none; pointer-events: none; }
  /* on a phone «Jugar» goes below, as wide as the card, and the text keeps its room */
  @media (max-width: 480px) { .turn .game.first { flex-wrap: wrap; } .turn .game.first .play { flex: 1 1 100%; justify-content: center; } }
  .thumb { flex: none; position: relative; width: 40px; height: 40px; border: 2px solid var(--board-line); }
  .thumb.big { width: 60px; height: 60px; }
  .thumb > span { position: absolute; inset: 7px; background: var(--center-bg, var(--surface-2)); border: 1.5px solid var(--board-line); display: grid; place-items: center; }
  .thumb.big > span { inset: 10px; }

  /* minmax(0, 1fr): on a narrow phone nothing pushes the column past the screen */
  .pair { display: grid; grid-template-columns: minmax(0, 1fr); gap: 20px; }
  .pair > * { min-width: 0; }
  @media (min-width: 900px) { .home { max-width: 1000px; } .pair { grid-template-columns: 1.2fr 1fr; align-items: start; } }

  /* the last day, as a line with a mark for each thing */
  .timeline { list-style: none; margin: 0 0 0 16px; padding: 0; border-left: 3px solid var(--board-line); }
  .timeline li { position: relative; display: grid; gap: 2px; padding: 4px 0 14px 26px; }
  .timeline .dot { position: absolute; left: -17px; top: 2px; width: 30px; height: 30px; border-radius: 50%; display: grid; place-items: center;
    background: var(--surface); border: 2px solid var(--board-line); color: var(--accent); }
  .timeline a { color: var(--text); text-decoration: none; line-height: 1.4; }
  .timeline a:hover { text-decoration: underline; }
  .paper-link { justify-self: start; max-width: 100%; white-space: normal; text-align: left; }

  .tiles { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(min(140px, 100%), 1fr)); gap: 10px; }
  .tile { position: relative; display: grid; gap: 2px; padding: 12px; align-content: start; }
  .tile :global(.icon) { position: absolute; top: 10px; right: 10px; color: var(--accent); }
  .tile b { font-family: var(--f-display); font-size: 1.5rem; line-height: 1.1; padding-right: 1.6em; overflow-wrap: anywhere; }

  .shortcuts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  @media (min-width: 700px) { .shortcuts { grid-template-columns: repeat(4, minmax(0, 1fr)); } }
  .shortcuts a { display: grid; justify-items: center; gap: 6px; padding: 14px 8px; text-align: center; color: var(--text); text-decoration: none;
    font-family: var(--f-label, var(--f-heading)); text-transform: uppercase; letter-spacing: 0.04em; font-weight: 600; font-size: 0.85rem; }
  .shortcuts a :global(.icon) { color: var(--accent); }
</style>
