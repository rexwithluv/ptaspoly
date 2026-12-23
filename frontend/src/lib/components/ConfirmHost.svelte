<script lang="ts">
  import { answerConfirm, confirmState } from '$lib/confirm.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import Sheet from './Sheet.svelte';
</script>

{#if confirmState.request}
  {@const r = confirmState.request}
  <Sheet label={r.title} role="alertdialog" onclose={() => answerConfirm(false)}>
    <h2>{r.title}</h2>
    <p>{r.body}</p>
    <div class="row actions">
      <!-- the safe choice gets the focus -->
      <!-- svelte-ignore a11y_autofocus -->
      <button class="secondary" autofocus onclick={() => answerConfirm(false)}>{t('common.cancel')}</button>
      <button class:quiet={r.danger} class:danger={r.danger} onclick={() => answerConfirm(true)}>{#if r.danger}<Icon name="alert" />{/if}{r.confirm}</button>
    </div>
  </Sheet>
{/if}

<style>
  .actions { justify-content: flex-end; gap: 8px; flex-wrap: wrap; }
</style>
