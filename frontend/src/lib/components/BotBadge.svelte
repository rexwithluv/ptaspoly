<script lang="ts">
  /* A bot's mark (#250): the icon and the word, never colour alone. */
  import Icon from './Icon.svelte';
  import { t } from '$lib/i18n/index.svelte';
</script>

<span class="badge bot"><Icon name="bot" /> {t('bot.badge')}</span>

<style>
  .bot { display: inline-flex; align-items: center; gap: 4px; white-space: nowrap; }
</style>
