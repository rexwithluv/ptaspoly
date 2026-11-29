<script lang="ts">
  import { APP_NAME, APP_VERSION } from '$lib/brand';
  import '../app.css';
  import { onMount } from 'svelte';
  import { goto, onNavigate } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api } from '$lib/api';
  import { i18n, setLocale, t } from '$lib/i18n/index.svelte';
  import { loadMe, session, setMe } from '$lib/session.svelte';
  import ConfirmHost from '$lib/components/ConfirmHost.svelte';
  import Toasts from '$lib/components/Toasts.svelte';
  import IconSprite from '$lib/icons/IconSprite.svelte';
  import { adoptServerPrefs, applyTheme } from '$lib/theme.svelte';

  let { children } = $props();
  const PUBLIC = ['/login', '/invite', '/forgot', '/reset', '/verify', '/privacy', '/terms', '/cookies', '/help'];
  const isPublic = $derived(PUBLIC.some((p) => page.url.pathname.startsWith(base + p)));
  let loadError = $state(false);

  applyTheme();

  onMount(async () => {
    document.documentElement.lang = i18n.locale;
    try {
      const me = await loadMe();
      adoptServerPrefs(me?.ui_prefs);
      loadError = false;
    } catch {
      loadError = true;
    }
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

  $effect(() => {
    if (session.loaded && !session.me && !isPublic) {
      const next = page.url.pathname + page.url.search;
      goto(`${base}/login?next=${encodeURIComponent(next)}`, { replaceState: true });
    }
  });

  async function logout() {
    await api('/auth/logout', { method: 'POST' }).catch(() => {});
    setMe(null);
    goto(`${base}/login`);
  }

  async function acceptLegal() {
    const me = await api('/me/legal-acceptances', { method: 'POST', body: { documents: session.me?.legal_pending } });
    setMe(me);
  }
</script>

<IconSprite />
<header>
  <a class="brand" href="{base}/">
    <svg width="30" height="30" aria-hidden="true"><use href="#i-logo" /></svg>
    <span>{APP_NAME}</span>
  </a>
  <nav>
    {#if session.me}
      <a href="{base}/" aria-current={page.url.pathname === base + '/' || page.url.pathname === base ? 'page' : undefined}>{t('nav.games')}</a>
      <a href="{base}/profile" aria-current={page.url.pathname.startsWith(base + '/profile') ? 'page' : undefined}>{t('nav.profile')}</a>
      <button class="link" onclick={logout}>{t('nav.logout')}</button>
    {:else}
      <select aria-label={t('lang.label')} value={i18n.locale} onchange={(e) => setLocale((e.currentTarget as HTMLSelectElement).value as 'es' | 'gl')}>
        <option value="es">ES</option><option value="gl">GL</option>
      </select>
    {/if}
  </nav>
</header>

<main>
  {#if loadError}
    <div class="narrow"><div class="error">{t('err.network')} <button class="small" onclick={() => location.reload()}>{t('common.retry')}</button></div></div>
  {:else if !session.loaded && !isPublic}
    <p class="center muted" style="margin-top:20vh">{t('common.loading')}</p>
  {:else if session.me || isPublic}
    {@render children()}
  {/if}
</main>

{#if session.me && session.me.legal_pending.length && !isPublic}
  <div class="modal-backdrop">
    <div class="card modal stack" role="dialog" aria-modal="true">
      <h2>{t('legal.update_title')}</h2>
      <p>{t('legal.update_text')}</p>
      <ul>
        {#each session.me.legal_pending as doc}
          <li><a href="{base}/{doc}" target="_blank" rel="noopener">{t(`legal.${doc}`)}</a></li>
        {/each}
      </ul>
      <button onclick={acceptLegal}>{t('legal.accept')}</button>
    </div>
  </div>
{/if}

<Toasts />
<ConfirmHost />

<footer class="muted small">
  <a href="{base}/help">{t('nav.help')}</a> ·
  <a href="{base}/privacy">{t('legal.privacy')}</a> ·
  <a href="{base}/terms">{t('legal.terms')}</a> ·
  <a href="{base}/cookies">{t('legal.cookies')}</a>
  <div>{t('footer.made_with')}</div>
  <div class="version">{APP_NAME} {APP_VERSION}</div>
</footer>

<style>
  header {
    position: sticky; top: 0; z-index: 10;
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    padding: calc(8px + env(safe-area-inset-top)) 16px 8px;
    background: color-mix(in srgb, var(--bg) 92%, transparent);
    backdrop-filter: blur(8px);
    border-bottom: 1px solid var(--border);
  }
  .brand { display: flex; align-items: center; gap: 8px; font-family: var(--f-display); font-weight: var(--display-weight); text-transform: var(--display-case); font-size: 1.25rem; color: var(--text); text-decoration: none; }
  nav { display: flex; gap: 12px; align-items: center; }
  nav a { color: var(--text); text-decoration: none; font-weight: 700; }
  nav a[aria-current='page'] { color: var(--primary); }
  nav select { width: auto; min-height: 36px; margin: 0; padding: 4px 8px; }
  main { min-height: 70dvh; }
  footer { text-align: center; padding: 24px 16px 32px; }
  footer a { color: var(--muted); }
  .version { margin-top: 4px; font-family: var(--f-num); font-variant-numeric: tabular-nums; }
  .modal-backdrop { position: fixed; inset: 0; background: rgb(0 0 0 / 0.4); display: grid; place-items: center; z-index: 50; padding: 16px; }
  .modal { max-width: 420px; width: 100%; }
</style>
