<script lang="ts">
  import { adminBack } from '$lib/back';
  import Icon from '$lib/components/Icon.svelte';
  import { APP_NAME, APP_VERSION, SOURCE_URL } from '$lib/brand';
  import '../app.css';
  import { onMount } from 'svelte';
  import { goto, onNavigate } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError, UNCONFIRMED } from '$lib/api';
  import { errorMessage, i18n, setLocale, t } from '$lib/i18n/index.svelte';
  import { leave, leaving, loadMe, session, setMe } from '$lib/session.svelte';
  import AccountMenu from '$lib/components/AccountMenu.svelte';
  import ConfirmEmail from '$lib/components/ConfirmEmail.svelte';
  import ConfirmHost from '$lib/components/ConfirmHost.svelte';
  import Toasts from '$lib/components/Toasts.svelte';
  import PushNotice from '$lib/components/PushNotice.svelte';
  import InstallBanner from '$lib/components/InstallBanner.svelte';
  import UpdateNotice from '$lib/components/UpdateNotice.svelte';
  import IconSprite from '$lib/icons/IconSprite.svelte';
  import { PUBLIC_SITE_URL } from '$env/static/public';
  import { PUBLIC_PAGES, publicPage } from '$lib/site';
  import { setMenuMusic } from '$lib/music';
  import { MENU_TRACK } from '$lib/soundtrack';
  import { toast } from '$lib/toast.svelte';
  import { applyTheme, season, ui } from '$lib/theme.svelte';
  import { turns, waitsForYou, watchTurns } from '$lib/turns.svelte';
  import { watchFriends } from '$lib/friends.svelte';
  import { isStandalone, platform } from '$lib/push';
  import { gameBar } from '$lib/gamebar.svelte';
  import BarCash from '$lib/components/BarCash.svelte';
  import SeasonFall from '$lib/components/SeasonFall.svelte';
  import SeasonString from '$lib/components/SeasonString.svelte';
  import TurnStrip from '$lib/components/TurnStrip.svelte';

  let { children } = $props();
  const PUBLIC = ['/hello', '/login', '/register', '/join', '/invite', '/forgot', '/reset', '/verify', '/privacy', '/terms', '/cookies', '/help', '/news'];
  const isPublic = $derived(PUBLIC.some((p) => page.url.pathname.startsWith(base + p)) || !!page.error);
  /** the days to confirm the address are over (v3): one screen, and nothing else is asked to the server */
  const locked = $derived(!!session.me?.must_verify);
  // the menus' music, with the same setting as the game's: only once you are in, and never on the
  // entrance or the legal pages. A game that is being played puts its own on top (lib/music.ts)
  const menuTrack = $derived(ui.music && ui.sound && session.me && !isPublic && !locked ? MENU_TRACK : null);
  $effect(() => setMenuMusic(menuTrack, ui.music_volume / 100));
  let loadError = $state(false);

  applyTheme();

  // the search engines: each public page with its own description, and everything else out of them (lib/site.ts)
  const listed = $derived(page.error ? null : publicPage(page.url.pathname.slice(base.length)));
  $effect(() => {
    if (listed) document.querySelector('meta[name="description"]')?.setAttribute('content', t(PUBLIC_PAGES[listed]));
  });

  onMount(async () => {
    document.documentElement.lang = i18n.locale;
    try {
      await loadMe();
      loadError = false;
    } catch {
      loadError = true;
    }
  });

  onMount(() => {
    const again = () => { if (!session.me?.must_verify) loadMe().catch(() => {}); };
    window.addEventListener(UNCONFIRMED, again);
    return () => window.removeEventListener(UNCONFIRMED, again);
  });

  // smooth page changes where the browser supports View Transitions
  onNavigate((navigation) => {
    if (!document.startViewTransition || navigation.from?.url.pathname === navigation.to?.url.pathname) return;
    return new Promise((resolve) => {
      document.startViewTransition(async () => {
        resolve();
        await navigation.complete;
      });
    });
  });

  // your games, live, for the "your turn elsewhere" indicator and sound (issue #53)
  const onScreen = () => page.params.id ?? null;
  const userId = $derived(locked ? undefined : session.me?.id);
  $effect(() => {
    if (userId) return watchTurns(onScreen);
  });
  // friend requests waiting (#26): the number in the account menu, and a notice when one arrives
  $effect(() => {
    if (userId) return watchFriends();
  });
  const waiting = $derived(turns.games.filter((g) => waitsForYou(g) && g.id !== page.params.id));
  const onHome = $derived(page.url.pathname === base + '/' || page.url.pathname === base);
  const path = $derived(page.url.pathname.slice(base.length));
  const onList = $derived(page.url.pathname === base + '/games' || page.url.pathname === base + '/games/');
  // the sections, always in sight outside a game (#299): the coin is Home, then an icon each, with its
  // name when there is room for it. «Cómo se juega» lives in the account menu and the footer
  const SECTIONS = [
    { path: '/games', icon: 'dice', name: 'nav.games' },
    { path: '/friends', icon: 'people', name: 'nav.friends' }
  ] as const;
  /** the page itself, or one that belongs to the section (a board is looked at while creating a game) */
  const current = (section: string) => (path.replace(/\/$/, '') === section ? 'page' : path.startsWith(`${section}/`) || (section === '/games' && path.startsWith('/boards/')) ? 'true' : undefined);
  // inside a game the header is the game's (proposal A): back, name, round and the turn strip
  const inGame = $derived(!!gameBar.name && !!session.me);
  /** the administration looking at somebody's game: the arrow goes back to its panel */
  const watching = $derived(page.url.searchParams.has('admin'));
  // your money in a game (#310): in the turn strip, or under the game's name where that has no room
  const NARROW_QUERY = '(max-width: 599px)';
  let phone = $state(typeof matchMedia === 'function' && matchMedia(NARROW_QUERY).matches);
  $effect(() => {
    const mq = matchMedia(NARROW_QUERY);
    const change = () => (phone = mq.matches);
    mq.addEventListener('change', change);
    return () => mq.removeEventListener('change', change);
  });

  // what the sticky header takes, for whatever sticks or scrolls under it (--top-chrome)
  let headerH = $state(0);
  const festive = $derived(season());
  $effect(() => {
    if (headerH) document.documentElement.style.setProperty('--top-chrome', `${headerH}px`);
  });

  $effect(() => {
    if (session.loaded && !session.me && !isPublic) {
      if (leaving.to) {
        goto(`${base}${leaving.to}`, { replaceState: true });
        leaving.to = null;
        return;
      }
      // the address alone is the front page (v3), or the sign-in page if the app is installed; a link to
      // anywhere else keeps its place through the sign-in
      if (onHome) {
        goto(`${base}${isStandalone() ? '/login' : '/hello'}`, { replaceState: true });
        return;
      }
      const next = page.url.pathname + page.url.search;
      goto(`${base}/login?next=${encodeURIComponent(next)}`, { replaceState: true });
    }
  });

  async function logout() {
    await api('/auth/logout', { method: 'POST' }).catch(() => {});
    if (isPublic) { setMe(null); goto(`${base}/login`); } else leave('/login');
  }

  // "what's new" notice: a card above the page, never in the way of playing (issue #62)
  // not inside a game, where it pushed the board down: there the account menu says «nueva»
  const showNews = $derived(!!session.me?.news.length && !isPublic && !session.me.legal_pending.length && !inGame && !locked);
  async function dismissNews() {
    try {
      setMe(await api('/me/news-seen', { method: 'POST' }));
    } catch (e) {
      toast(errorMessage(e instanceof ApiError ? e.code : undefined), 'error');
    }
  }

  let accepting = $state(false);
  let legalError = $state<string | null>(null);
  let legalTitle = $state<HTMLElement>();
  $effect(() => legalTitle?.focus());
  async function acceptLegal() {
    accepting = true;
    legalError = null;
    try {
      setMe(await api('/me/legal-acceptances', { method: 'POST', body: { documents: session.me?.legal_pending } }));
    } catch (e) {
      legalError = errorMessage(e instanceof ApiError ? e.code : undefined);
    } finally {
      accepting = false;
    }
  }
</script>

<svelte:head>
  {#if listed}<link rel="canonical" href="{PUBLIC_SITE_URL}{base}{listed}" />
  {:else}<meta name="robots" content="noindex" />{/if}
</svelte:head>

<IconSprite />
{#if festive}<SeasonFall season={festive} /><SeasonString season={festive} top={headerH} />{/if}
<header bind:offsetHeight={headerH} class:in-game={inGame}>
  <div class="top">
    {#if inGame}
      <div class="game-title">
        <a class="back" href={base + (watching ? adminBack(page.url.searchParams.get('admin')) : '/games')}><Icon name="back" /><span class="back-label">{t(watching ? 'admin.title' : 'game.back')}</span></a>
        <div class="titles">
          <h1>{gameBar.name}</h1>
          {#if phone && gameBar.cash !== null}
            <p class="sub with-cash"><BarCash cash={gameBar.cash} /><span class="round">{gameBar.round}</span></p>
          {:else if gameBar.sub}<p class="sub">{gameBar.sub}</p>{/if}
        </div>
      </div>
    {:else if session.me && !locked}
      <nav aria-label={t('nav.sections')}>
        <a class="coin" href="{base}/" title={t('nav.home')} aria-current={onHome ? 'page' : undefined}>
          <svg width="32" height="32" aria-hidden="true"><use href="#i-logo" /></svg><span class="vh">{t('nav.home')}</span>
        </a>
        {#each SECTIONS as s (s.path)}
          <a href="{base}{s.path}" title={t(s.name)} aria-current={current(s.path)}>
            <span class="ic"><Icon name={s.icon} size="22px" />{#if s.path === '/friends' && session.me.friend_requests}<i class="count" aria-hidden="true">{session.me.friend_requests}</i>{/if}</span>
            <span class="label">{t(s.name)}</span>{#if s.path === '/friends' && session.me.friend_requests}<span class="vh">, {t('friends.unanswered', { n: session.me.friend_requests })}</span>{/if}
          </a>
        {/each}
      </nav>
    {:else}
      <a class="brand" href="{base}/">
        <svg width="30" height="30" aria-hidden="true"><use href="#i-logo" /></svg>
        <!-- until we know who you are, the coin alone: the sections come next to it -->
        {#if session.loaded}<span>{APP_NAME}</span>{:else}<span class="vh">{APP_NAME}</span>{/if}
      </a>
    {/if}
    <div class="tools">
      {#if session.me && !locked}
        {#if waiting.length && !onList && !onHome}
          <a class="turns" href={waiting.length === 1 ? `${base}/games/${waiting[0].id}` : `${base}/games`}
            title={waiting.length === 1 ? waiting[0].name : undefined}>
            <Icon name="dice" />
            <span class="label">{t('turns.label', { n: waiting.length })}</span>
            <span class="count" aria-hidden="true">{waiting.length}</span>
          </a>
        {/if}
        {#if inGame && gameBar.tools}<span class="game-tools">{@render gameBar.tools()}</span>{/if}
        <!-- profile, settings, news, administration and sign out live in the account menu (#111) -->
        <AccountMenu onlogout={logout} friends={inGame} />
      {:else}
        <select aria-label={t('lang.label')} value={i18n.locale} onchange={(e) => setLocale((e.currentTarget as HTMLSelectElement).value as 'es' | 'gl')}>
          <option value="es">ES</option><option value="gl">GL</option>
        </select>
      {/if}
    </div>
  </div>
  {#if inGame && gameBar.active}<TurnStrip bar={gameBar} cash={!phone} />{/if}
</header>

<main class:hung={festive && !inGame}>
  {#if loadError}
    <div class="narrow"><div class="error">{t('err.network')} <button class="small" onclick={() => location.reload()}>{t('common.retry')}</button></div></div>
  {:else if !isPublic && !session.me}
    <!-- (without a session too: it stays while it takes you to the front page) -->
    <p class="center muted loading" style="margin-top:20vh">{t('common.loading')}</p>
  {:else}
    {#if showNews && session.me}
      <aside class="news card row" aria-label={t('news.title')}>
        <Icon name="spark" />
        <span class="grow">{t('news.notice', { app: APP_NAME, v: session.me.news[0], n: session.me.news.length })}</span>
        <a class="btn secondary small" href="{base}/news">{t('news.see')}</a>
        <button class="quiet small" onclick={dismissNews}>{t('news.dismiss')}</button>
      </aside>
    {/if}
    <!-- only on the games list: inside a game it would push the board down -->
    {#if session.me && onHome && !locked}<InstallBanner />{/if}
    <!-- one thing at a time: on a phone's browser, Home already suggests installing the app -->
    {#if session.me && !locked && (onList || (onHome && (platform() === 'desktop' || isStandalone())))}<PushNotice />{/if}
    {#if locked && !isPublic}<ConfirmEmail onlogout={logout} />{:else}{@render children()}{/if}
  {/if}
</main>

{#if session.me && session.me.legal_pending.length && !isPublic && !locked}
  <div class="modal-backdrop">
    <div class="card dialog modal stack" role="dialog" aria-modal="true" aria-labelledby="legal-title">
      <h2 id="legal-title" tabindex="-1" bind:this={legalTitle}>{t('legal.update_title')}</h2>
      <p>{t('legal.update_text')}</p>
      <ul>
        {#each session.me.legal_pending as doc}
          <li><a href="{base}/{doc}" target="_blank" rel="noopener">{t(`legal.${doc}`)}</a></li>
        {/each}
      </ul>
      {#if legalError}<p class="error" role="alert">{legalError}</p>{/if}
      <div class="row">
        <button onclick={acceptLegal} disabled={accepting}>{t('legal.accept')}</button>
        <button class="quiet" onclick={logout}>{t('nav.logout')}</button>
      </div>
    </div>
  </div>
{/if}

<Toasts />
<UpdateNotice />
<ConfirmHost />

<!-- the footer belongs to the home page and the other pages, not to a game: there every screen fits -->
{#if !inGame}
<footer class="muted small">
  <a href="{base}/help">{t('nav.help')}</a> ·
  {#if session.me && !locked}<a href="{base}/feedback">{t('feedback.title')}</a> ·{/if}
  <a href="{base}/privacy">{t('legal.privacy')}</a> ·
  <a href="{base}/terms">{t('legal.terms')}</a> ·
  <a href="{base}/cookies">{t('legal.cookies')}</a> ·
  <a href="{base}/news">{t('footer.release_notes')}</a> ·
  <a href={SOURCE_URL} rel="noopener">{t('footer.source')}</a>
  <div class="made">{t('footer.made_1')} <a href="https://github.com/rexwithluv" rel="noopener">@rexwithluv</a> {t('footer.made_2')}</div>
  <div class="version"><a href="{base}/news" title={t('news.title')}>{APP_NAME} {APP_VERSION}</a></div>
</footer>
{/if}

<style>
  header {
    position: sticky; top: 0; z-index: 10;
    /* opaque, no backdrop blur: iOS 26 extends a solid sticky header's colour under the status bar;
       a see-through one gets the system's own edge blur, which smudged the game's name (Home Screen app) */
    background: var(--bg);
    border-bottom: 1px solid var(--border);
  }
  .top {
    display: flex; align-items: center; justify-content: space-between; gap: 8px; min-height: 44px;
    padding: calc(8px + env(safe-area-inset-top)) max(16px, env(safe-area-inset-right)) 8px max(16px, env(safe-area-inset-left));
  }
  /* inside a game: back to the list, the game's name and its round, lined up with the page below */
  header.in-game .top { padding-inline: max(16px, env(safe-area-inset-left), calc((100% - 1140px) / 2 + 16px)); }
  .game-title { display: flex; align-items: center; gap: 8px; min-width: 0; }
  .back { display: inline-flex; align-items: center; gap: 4px; min-height: 44px; min-width: 44px; padding: 0 6px 0 0; color: var(--text); text-decoration: none; font-weight: 700; flex: none; }
  .titles { min-width: 0; }
  .titles h1 { margin: 0; font-size: 1.15rem; line-height: 1.15; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sub { margin: 0; font-size: 0.8rem; color: var(--muted); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .with-cash { display: flex; align-items: center; gap: 8px; }
  .with-cash .round { min-width: 0; overflow: hidden; text-overflow: ellipsis; }
  .brand { display: flex; align-items: center; gap: 8px; font-family: var(--f-display); font-weight: var(--display-weight); text-transform: var(--display-case); font-size: 1.25rem; color: var(--text); text-decoration: none; }
  nav { display: flex; align-items: center; gap: 4px; min-width: 0; }
  nav a {
    display: inline-flex; align-items: center; justify-content: center; gap: 7px; min-height: 44px; min-width: 44px; padding: 0 12px;
    color: var(--text); text-decoration: none; font-weight: 700; white-space: nowrap;
  }
  nav a:hover { background: var(--surface-2); border-radius: var(--radius-sm); }
  /* where you are: a line under it, not only a colour */
  nav a[aria-current] { box-shadow: inset 0 -3px 0 var(--accent); font-weight: 800; border-radius: 0; }
  nav .coin { padding: 0 8px; margin-left: -8px; }
  .ic { position: relative; display: inline-flex; }
  .ic .count {
    position: absolute; top: -8px; right: -10px; min-width: 17px; height: 17px; padding: 0 4px; border-radius: var(--radius-sm); display: grid; place-items: center;
    background: var(--accent); color: var(--accent-ink); font: 800 11px/1 var(--f-num);
  }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  .tools { display: flex; gap: 12px; align-items: center; flex: none; }
  a.turns {
    display: inline-flex; align-items: center; gap: 4px; min-height: 36px;
    background: var(--accent); color: var(--accent-ink); border-radius: var(--radius-choice); padding: 4px 10px;
    font-size: 0.85rem; font-weight: 700; text-decoration: none; white-space: nowrap;
  }
  a.turns .count { display: none; }
  /* the icons alone; their names are still read out, and show up under the pointer */
  @media (max-width: 859px) {
    nav .label { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  }
  /* on a phone: a die and "2"; the full sentence stays for screen readers */
  @media (max-width: 560px) {
    nav { gap: 2px; }
    nav a { padding: 0 8px; }
    .tools { gap: 8px; }
    a.turns .count { display: inline; }
    a.turns .label { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
    /* the arrow alone; «Partidas» is still its name */
    .back-label { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  }
  /* very small phones (320–380 px): everything a little closer, so the menu and the turns badge fit */
  @media (max-width: 380px) {
    .top { gap: 6px; padding-inline: max(12px, env(safe-area-inset-left)); }
    nav { gap: 0; }
    nav a { padding: 0 4px; min-width: 40px; }
    nav .coin { padding: 0 4px; margin-left: -4px; }
    .tools { gap: 4px; }
  }
  .tools select { width: auto; min-height: 36px; margin: 0; padding: 4px 8px; }
  main { flex: 1 0 auto; }
  main.hung { padding-top: 14px; } /* room for what hangs from the bar on a holiday (SeasonString) */
  footer { text-align: center; padding: 24px max(16px, env(safe-area-inset-right)) 32px max(16px, env(safe-area-inset-left)); }
  footer a { color: var(--muted); display: inline-block; min-height: 24px; line-height: 24px; padding: 0 2px; }
  footer { flex: none; }
  .made { margin-top: 6px; }
  .news { max-width: 960px; margin: 12px auto 0; width: calc(100% - 32px); gap: 10px; padding: 10px 14px; }
  .news .grow { flex: 1; min-width: 12em; }
  .version a { text-decoration: none; }
  .version { margin-top: 4px; font-family: var(--f-num); font-variant-numeric: tabular-nums; }
  .modal-backdrop { position: fixed; inset: 0; background: var(--scrim); display: grid; place-items: center; z-index: 50; padding: 16px; }
  .modal { max-width: 420px; width: 100%; }
  /* the game's tools live above the board on a desktop; on a phone they move up here (#151 study, A) */
  .game-tools { display: none; }
  @media (max-width: 899px) { .game-tools { display: inline-flex; gap: 4px; align-items: center; } }
</style>
