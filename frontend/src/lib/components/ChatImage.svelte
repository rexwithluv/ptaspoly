<script lang="ts">
  /*
   * A picture in the chat (#253): a thumbnail with the theme's corners that opens big in a dialog.
   * Always shown (nothing to unveil). Some days after the game ends the server erases it
   * (retention) and the message says «Imagen caducada» instead. Its text alternative says whose it is («Imagen de Ana») until
   * there is a way to write one. The file comes from an endpoint only the table can open.
   */
  import { API } from '$lib/api';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from './Icon.svelte';
  import Sheet from './Sheet.svelte';

  let { src, name, width, height, expired = false }: { src: string; name: string; width: number; height: number; expired?: boolean } = $props();
  const url = $derived(src.startsWith('data:') ? src : `${API}${src}`);
  const alt = $derived(t('wall.image_alt', { name }));
  let open = $state(false);
  let failed = $state(false);
</script>

{#if expired}
  <p class="muted small gone"><Icon name="image" size="1em" /> {t('wall.image_expired')}</p>
{:else if failed}
  <p class="muted small gone"><Icon name="image" size="1em" /> {t('wall.image_gone')}</p>
{:else}
  <button type="button" class="plain thumb" onclick={() => (open = true)} aria-label={t('wall.image_open', { name })} aria-haspopup="dialog">
    <img src={url} alt={alt} {width} {height} loading="lazy" decoding="async" onerror={() => (failed = true)} />
  </button>
{/if}

{#if open}
  <Sheet label={alt} wide onclose={() => (open = false)}>
    <div class="head">
      <h2 class="title"><Icon name="image" /> {alt}</h2>
      <!-- svelte-ignore a11y_autofocus -->
      <button type="button" class="secondary small" autofocus onclick={() => (open = false)}><Icon name="close" /> {t('wall.image_close')}</button>
    </div>
    <img class="big" src={url} {alt} {width} {height} />
  </Sheet>
{/if}

<style>
  .thumb { display: block; padding: 0; margin: 6px 0 0; border: 2px solid var(--board-line, var(--line)); border-radius: var(--radius-sm);
    background: var(--surface); overflow: hidden; max-width: min(100%, 280px); cursor: zoom-in; min-height: 0; box-shadow: none; }
  .thumb:focus-visible { outline: 3px solid var(--focus); outline-offset: 2px; }
  .thumb img { display: block; max-width: 100%; max-height: 220px; width: auto; height: auto; object-fit: contain; }
  .gone { margin: 4px 0 0; display: inline-flex; align-items: center; gap: 6px; }
  .head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
  .title { margin: 0; font-size: 1.05rem; display: inline-flex; align-items: center; gap: 8px; }
  .big { display: block; margin: 0 auto; max-width: 100%; max-height: 74dvh; width: auto; height: auto; object-fit: contain;
    border-radius: var(--radius-sm); border: 2px solid var(--board-line, var(--line)); background: var(--surface); }
</style>
