<script lang="ts">
  import { APP_NAME } from '$lib/brand';
  import { base } from '$app/paths';
  import { api } from '$lib/api';
  import Markdown from '$lib/components/Markdown.svelte';
  import ReadingLayout from '$lib/components/ReadingLayout.svelte';
  import { i18n, t } from '$lib/i18n/index.svelte';

  let markdown = $state<string | null>(null);
  // the manual's images live in the frontend's static/help-img; behind a base path they need its prefix
  const withBase = (md: string) => md.replaceAll('](/help-img/', `](${base}/help-img/`);
  $effect(() => {
    const locale = i18n.locale;
    api<{ markdown: string }>(`/help/rules?locale=${locale}`).then((r) => (markdown = r.markdown)).catch(() => {});
  });
</script>

<svelte:head><title>{t('nav.help')} · {APP_NAME}</title></svelte:head>
<ReadingLayout figures width={900}>
<article class="card" style="margin-top:16px">
  {#if markdown}<Markdown source={withBase(markdown)} />{:else}<p class="muted">{t('common.loading')}</p>{/if}
  <p><a href="{base}/boards">{t('boards.title')}</a>: {t('boards.help_link')}</p>
  <p><a href="{base}/news">{t('news.title')}</a>: {t('news.help_link')}</p>
</article>
</ReadingLayout>
