<script lang="ts">
  import { APP_NAME, APP_VERSION } from '$lib/brand';
  import { api } from '$lib/api';
  import Highlights from '$lib/components/Highlights.svelte';
  import Markdown from '$lib/components/Markdown.svelte';
  import ReadingLayout from '$lib/components/ReadingLayout.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { KIND_ICON, sections } from '$lib/news';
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
  // reading this page counts as having seen what's new; but first keep which versions were new,
  // so the page can tell them apart from the ones already read (#221)
  let unseen = $state<string[] | null>(null);
  $effect(() => {
    const me = session.me;
    if (!me || unseen !== null) return;
    unseen = [...me.news];
    if (me.news.length) api<Me>('/me/news-seen', { method: 'POST' }).then(setMe).catch(() => {});
  });
  const fresh = $derived(versions?.filter((v) => unseen?.includes(v.version)) ?? []);
  // what is new for you or, if you have read it all, the latest ones; the rest, folded: there are many
  const LATEST = 3;
  const open = $derived(fresh.length ? fresh : (versions ?? []).slice(0, LATEST));
  const older = $derived((versions ?? []).filter((v) => !open.includes(v)));

  const formatDay = (day: string) =>
    new Date(`${day}T12:00:00`).toLocaleDateString(i18n.locale === 'gl' ? 'gl-ES' : 'es-ES', { day: 'numeric', month: 'long', year: 'numeric' });
</script>

<svelte:head><title>{t('news.title')} · {APP_NAME}</title></svelte:head>
<ReadingLayout>
<div class="stack" style="margin-top:16px">
  <h1>{t('news.title')}</h1>
  <p class="muted">{t('news.intro', { app: APP_NAME, v: APP_VERSION })}</p>
  {#if failed}<p class="error">{t('err.network')}</p>
  {:else if versions === null}<p class="muted loading">{t('common.loading')}</p>
  {:else if versions.length === 0}<p class="muted">{t('news.empty')}</p>
  {:else}
    {#snippet entry(v: Version, isNew: boolean)}
      <article class="card stack" class:fresh={isNew}>
        <header class="vhead">
          <h2 data-toc={v.version.replace(/^v/, '')}>{#if isNew}<span class="badge turn">{t('news.new_badge')}</span>{/if}{t('news.version', { v: v.version.replace(/^v/, '') })}</h2>
          {#if v.date}<p class="muted small date">{formatDay(v.date)}</p>{/if}
        </header>
        {#if v.version === 'v3.0.0'}
          <Highlights />
          {@const parts = sections(v.markdown)}
          <details class="all"><summary><Icon name="next" /> {t('news.all')}</summary>
            {#if parts.intro}<Markdown source={parts.intro} />{/if}
            {#each parts.list as s (s.title)}
              <details class="part"><summary><Icon name="next" /> <span class="grow">{s.title}</span> <span class="n">{s.n}{" "}<span class="for-reader">{t('news.changes', { n: s.n })}</span></span></summary><Markdown source={s.markdown} /></details>
            {/each}
          </details>
        {:else}
          {@const parts = sections(v.markdown)}
          {#if parts.intro}<Markdown source={parts.intro} />{/if}
          {#each parts.list as s (s.title)}
            <section class="kind">
              <h3>{#if KIND_ICON[s.title]}<Icon name={KIND_ICON[s.title]} />{/if}{s.title}</h3>
              <Markdown source={s.markdown} />
            </section>
          {/each}
        {/if}
      </article>
    {/snippet}
    {#if fresh.length}<p class="since"><Icon name="spark" /> {t('news.since', { n: fresh.length })}</p>{/if}
    {#each open as v (v.version)}{@render entry(v, fresh.includes(v))}{/each}
    {#if older.length}
      <details class="older">
        <summary><Icon name="next" /> {t('news.older', { n: older.length })}</summary>
        <div class="stack">{#each older as v (v.version)}{@render entry(v, false)}{/each}</div>
      </details>
    {/if}
  {/if}
</div>
</ReadingLayout>

<style>
  .vhead h2 { margin: 0; display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
  .date { margin: 2px 0 0; }
  /* new, better and mended: each apart from the next, with its heading easy to find */
  .kind + .kind { margin-top: 12px; padding-top: 16px; border-top: 1.5px solid var(--line); }
  .kind h3 { display: flex; align-items: center; gap: 8px; margin: 0; font-size: 1.15rem; }
  .kind h3 :global(svg) { flex: none; width: 1.3em; height: 1.3em; color: var(--accent); }
  .kind :global(ul) { margin: 10px 0 0; display: grid; gap: 8px; }
  h2 .badge { font-family: var(--f-body); font-size: 0.8rem; }
  .since { display: flex; align-items: center; gap: 8px; margin: 0; font-weight: 800; }
  /* stronger than each theme's card border */
  :global(:root[data-skin]) article.card.fresh { border-left: 6px solid var(--accent); }
  .older > summary, .all > summary, .part > summary { cursor: pointer; min-height: 44px; display: flex; align-items: center; gap: 6px; list-style: none; font-weight: 800; padding: 8px 0; border-top: 2px dashed var(--line); }
  .older > summary::-webkit-details-marker, .all > summary::-webkit-details-marker, .part > summary::-webkit-details-marker { display: none; }
  .older > summary :global(svg), .all > summary :global(svg), .part > summary :global(svg) { flex: none; transition: transform 0.15s; }
  .older[open] > summary :global(svg), .all[open] > summary :global(svg), .part[open] > summary :global(svg) { transform: rotate(90deg); }
  .part > summary { border-top: 1.5px solid var(--line); }
  .grow { flex: 1; }
  .n { color: var(--muted); font-weight: 400; }
  .for-reader { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  .older > .stack { margin-top: 12px; }
</style>
