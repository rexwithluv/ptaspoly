<script lang="ts">
  import { APP_NAME, APP_VERSION } from '$lib/brand';
  import { api } from '$lib/api';
  import Markdown from '$lib/components/Markdown.svelte';
  import { i18n, t } from '$lib/i18n/index.svelte';
  import { session, setMe, type Me } from '$lib/session.svelte';

  type Version = { version: string; date: string | null; markdown: string };
  let versions = $state<Version[] | null>(null);
  let failed = $state(false);

  $effect(() => {
    api<{ versions: Version[] }>('/help/changelog')
      .then((r) => (versions = r.versions))
      .catch(() => (failed = true));
  });
  // reading this page counts as having seen what's new
  $effect(() => {
    if (session.me?.news.length) api<Me>('/me/news-seen', { method: 'POST' }).then(setMe).catch(() => {});
  });

  const formatDay = (day: string) =>
    new Date(`${day}T12:00:00`).toLocaleDateString(i18n.locale === 'gl' ? 'gl-ES' : 'es-ES', { day: 'numeric', month: 'long', year: 'numeric' });
</script>

<svelte:head><title>{t('news.title')} · {APP_NAME}</title></svelte:head>
<div class="container stack" style="margin-top:16px; max-width: 760px">
  <h1>{t('news.title')}</h1>
  <p class="muted">{t('news.intro', { app: APP_NAME, v: APP_VERSION })}</p>
  {#if failed}<p class="error">{t('err.network')}</p>
  {:else if versions === null}<p class="muted">{t('common.loading')}</p>
  {:else if versions.length === 0}<p class="muted">{t('news.empty')}</p>
  {:else}
    {#each versions as v (v.version)}
      <article class="card stack">
        <h2>{t('news.version', { v: v.version })}{#if v.date}<span class="muted small date"> · {formatDay(v.date)}</span>{/if}</h2>
        <Markdown source={v.markdown} />
      </article>
    {/each}
  {/if}
</div>

<style>
  .date { font-family: var(--f-body); font-weight: 400; margin-left: 0.3em; }
</style>
