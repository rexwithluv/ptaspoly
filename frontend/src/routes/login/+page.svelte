<script lang="ts">
  import { APP_NAME } from '$lib/brand';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import { setMe } from '$lib/session.svelte';

  let email = $state('');
  let code = $state('');
  let password = $state('');
  let error = $state<string | null>(null);
  let busy = $state(false);

  function safeNext(): string {
    const next = page.url.searchParams.get('next') ?? '';
    return next.startsWith(base + '/') && !next.startsWith('//') ? next : `${base}/`;
  }

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    busy = true;
    error = null;
    try {
      const r = await api('/auth/login', { method: 'POST', body: { email, password } });
      setMe(r.user);
      goto(safeNext());
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
    } finally {
      busy = false;
    }
  }
</script>

<div class="landing">
<div class="narrow stack enter">
  <div class="center">
    <svg width="72" height="72" aria-hidden="true"><use href="#i-logo" /></svg>
    <h1>{APP_NAME}</h1>
    <p class="muted">{t('app.tagline')}</p>
  </div>
  <form class="card stack" onsubmit={submit}>
    <ErrorBox message={error} />
    <label>{t('auth.email')}<input type="email" autocomplete="email" required bind:value={email} /></label>
    <label>{t('auth.password')}<input type="password" autocomplete="current-password" required bind:value={password} /></label>
    <div class="row actions">
      <button type="submit" disabled={busy}>{t('auth.login')}</button>
      <a href="{base}/forgot" class="small">{t('auth.forgot')}</a>
    </div>
  </form>
  <form class="card stack" onsubmit={(e) => { e.preventDefault(); if (code.trim()) goto(`${base}/invite/${encodeURIComponent(code.trim().toUpperCase())}`); }}>
    <label>{t('login.have_code')}<input autocomplete="off" autocapitalize="characters" maxlength="32" placeholder={t('login.code')} bind:value={code} /></label>
    <button class="secondary" type="submit" disabled={!code.trim()}>{t('login.use_code')}</button>
  </form>
  <p class="center muted small">{t('auth.no_account')}</p>
</div>

<!-- for whoever arrives without an account: what this is, in a few lines -->
<section class="about card stack" aria-labelledby="about-title">
  <h2 id="about-title">{t('about.title', { app: APP_NAME })}</h2>
  <p>{t('about.intro')}</p>
  <ol class="steps">
    <li><strong>{t('about.step1')}</strong> {t('about.step1_text')}</li>
    <li><strong>{t('about.step2')}</strong> {t('about.step2_text')}</li>
    <li><strong>{t('about.step3')}</strong> {t('about.step3_text')}</li>
  </ol>
  <p class="muted small">{t('about.free')}</p>
  <p><a href="{base}/help">{t('about.rules')}</a> · <a href="{base}/news">{t('news.title')}</a></p>
</section>
</div>

<style>
  .landing { display: grid; gap: 16px; padding-bottom: 16px; }
  .about { max-width: 480px; margin: 0 auto; width: calc(100% - 32px); box-sizing: border-box; }
  .about h2 { margin: 0; }
  .steps { margin: 0; padding-left: 1.3em; display: grid; gap: 6px; }
  @media (min-width: 900px) {
    .landing { grid-template-columns: minmax(0, 480px) minmax(0, 440px); justify-content: center; align-items: start; column-gap: 32px; padding-top: 16px; }
    .enter { margin: 0; }
    .about { margin: 16px 0 0; width: auto; }
  }
</style>
