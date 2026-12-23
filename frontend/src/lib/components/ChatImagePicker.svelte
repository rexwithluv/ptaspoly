<script lang="ts">
  /*
   * Attaching a picture to a chat message (#253): the button to choose one (a phone has no
   * Ctrl+V to speak of) and, once there is one, its preview with a button to take it away.
   * Pasting into the box is handled by the chat itself, which calls `onpick` too.
   */
  import { t } from '$lib/i18n/index.svelte';
  import type { PreparedImage } from '$lib/chat-image';
  import Icon from './Icon.svelte';

  let { draft, preparing, disabled = false, onpick, onremove, part }: {
    draft: PreparedImage | null;
    preparing: boolean;
    disabled?: boolean;
    onpick: (file: File) => void;
    onremove: () => void;
    /** the button goes in the row with the text, the preview above it */
    part: 'button' | 'preview';
  } = $props();
  let input: HTMLInputElement | undefined = $state();

  function chosen(e: Event) {
    const el = e.currentTarget as HTMLInputElement;
    const file = el.files?.[0];
    el.value = ''; // the same file can be chosen again after removing it
    if (file) onpick(file);
  }
</script>

{#if part === 'button'}
  <input bind:this={input} type="file" accept="image/*" hidden onchange={chosen} />
  <button type="button" class="secondary attach" disabled={disabled || preparing} aria-label={t('wall.image_add')} title={t('wall.image_add')}
    onclick={() => input?.click()}><Icon name="image" /></button>
{:else if preparing || draft}
  <div class="draft" role="group" aria-label={t('wall.image_draft')}>
    {#if draft}
      <img src={draft.dataUrl} alt={t('wall.image_draft')} width={draft.width} height={draft.height} />
      <button type="button" class="secondary small remove" onclick={onremove}><Icon name="close" /> {t('wall.image_remove')}</button>
    {:else}
      <span class="muted small" role="status">{t('wall.image_preparing')}</span>
    {/if}
  </div>
{/if}

<style>
  .attach { margin: 0; flex-shrink: 0; width: 44px; min-height: 44px; padding: 0; }
  .draft { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .draft img { display: block; max-height: 72px; max-width: 120px; width: auto; height: auto; object-fit: contain;
    border-radius: var(--radius-sm); border: 2px solid var(--board-line, var(--line)); background: var(--surface); }
  .remove { display: inline-flex; align-items: center; gap: 6px; margin: 0; }
</style>
