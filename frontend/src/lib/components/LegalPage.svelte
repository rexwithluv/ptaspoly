<script lang="ts">
  import { api } from '$lib/api';
  import { i18n, t } from '$lib/i18n/index.svelte';
  import Markdown from './Markdown.svelte';
  import ReadingLayout from './ReadingLayout.svelte';

  let { document }: { document: 'privacy' | 'terms' | 'cookies' } = $props();
  let markdown = $state<string | null>(null);
  let failed = $state(false);

  $effect(() => {
    const locale = i18n.locale;
    api<{ markdown: string }>(`/legal/${document}?locale=${locale}`)
      .then((r) => (markdown = r.markdown))
      .catch(() => (failed = true));
  });
</script>

<ReadingLayout width={900}>
<article class="card" style="margin-top:16px">
  {#if markdown}<Markdown source={markdown} />
  {:else if failed}<p class="error">{t('err.network')}</p>
  {:else}<p class="muted">{t('common.loading')}</p>{/if}
</article>
</ReadingLayout>
