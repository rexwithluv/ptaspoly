<script lang="ts">
  import { APP_NAME } from '$lib/brand';
  import { base } from '$app/paths';
  import { api } from '$lib/api';
  import Markdown from '$lib/components/Markdown.svelte';
  import PracticeCard from '$lib/components/PracticeCard.svelte';
  import ReadingLayout from '$lib/components/ReadingLayout.svelte';
  import { i18n, t } from '$lib/i18n/index.svelte';
  import { session } from '$lib/session.svelte';
  import { turns } from '$lib/turns.svelte';

  const practice = $derived(turns.games.find((g) => g.practice && g.status === 'active')?.id ?? null);
  let markdown = $state<string | null>(null);
  $effect(() => {
    const locale = i18n.locale;
    api<{ markdown: string }>(`/help/rules?locale=${locale}`).then((r) => (markdown = r.markdown)).catch(() => {});
  });
</script>

<svelte:head><title>{t('nav.help')} · {APP_NAME}</title></svelte:head>
<ReadingLayout figures width={960}>
{#if session.me}<div class="learn"><PracticeCard going={practice} /></div>{/if}
<article class="card" style="margin-top:16px">
  {#if markdown}
  <Markdown source={markdown} />
  <p><a href="{base}/news">{t('news.title')}</a>: {t('news.help_link')}</p>
  {#if session.me}<p class="ask">{t('feedback.help_text')} <a class="btn secondary small" href="{base}/feedback">{t('feedback.help_go')}</a></p>{/if}
  {:else}<p class="muted loading">{t('common.loading')}</p>{/if}
</article>
</ReadingLayout>

<style>
  .ask { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; }
  .learn { margin-top: 16px; max-width: 560px; }
</style>
