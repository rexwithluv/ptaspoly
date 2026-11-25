<script lang="ts">
  import { api } from '$lib/api';
  import Markdown from '$lib/components/Markdown.svelte';
  import { i18n, t } from '$lib/i18n/index.svelte';

  let markdown = $state<string | null>(null);
  $effect(() => {
    const locale = i18n.locale;
    api<{ markdown: string }>(`/help/rules?locale=${locale}`).then((r) => (markdown = r.markdown)).catch(() => {});
  });
</script>

<svelte:head><title>{t('nav.help')} · Casiña</title></svelte:head>
<article class="container card" style="margin-top:16px; max-width: 760px">
  {#if markdown}<Markdown source={markdown} />{:else}<p class="muted">{t('common.loading')}</p>{/if}
</article>
