<script lang="ts">
  /* «Tableros» without a board: straight to the one new games use by default. */
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { api, ApiError } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import { errorMessage, t } from '$lib/i18n/index.svelte';

  type BoardOption = { id: string; default: boolean };
  let error = $state<string | null>(null);

  $effect(() => {
    api<BoardOption[]>('/boards')
      .then((boards) => {
        const pick = boards.find((b) => b.default) ?? boards[0];
        if (pick) goto(`${base}/boards/${pick.id}`, { replaceState: true });
      })
      .catch((err) => (error = errorMessage(err instanceof ApiError ? err.code : undefined)));
  });
</script>

<div class="container">
  <h1>{t('boards.title')}</h1>
  <ErrorBox message={error} />
  {#if !error}<p class="muted">{t('common.loading')}</p>{/if}
</div>
