<script lang="ts">
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import Icon from '$lib/components/Icon.svelte';
  import { t } from '$lib/i18n/index.svelte';
</script>

<div class="narrow stack center" style="margin-top:24px">
  <h1>{page.status === 404 ? t('notfound.title') : t('err.generic')}</h1>
  {#if page.status === 404}<p>{t('notfound.text')}</p>{/if}
  <p><a class="btn secondary" href="{base}/"><Icon name="back" />{t('notfound.start')}</a></p>
</div>
