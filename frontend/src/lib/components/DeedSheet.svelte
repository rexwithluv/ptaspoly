<script lang="ts">
  /* Share your deed (v3): the picture as it will go, and sending it or keeping it. */
  import { onMount } from 'svelte';
  import { APP_NAME } from '$lib/brand';
  import { deedText, drawDeed } from '$lib/deed';
  import { t } from '$lib/i18n/index.svelte';
  import type { Profile } from '$lib/profile';
  import Icon from './Icon.svelte';
  import Sheet from './Sheet.svelte';

  let { data, onclose }: { data: Profile; onclose: () => void } = $props();
  let url = $state<string | null>(null); // to keep it
  let shown = $state(''); // to see it: the page's Content-Security-Policy allows only data: images
  let failed = $state(false);
  let file: File | null = null;
  let canShare = $state(false);
  const fileName = $derived(`${APP_NAME.toLowerCase()}-${data.person.username ?? data.person.id}.png`);

  onMount(() => {
    let gone = false;
    // ready before the button is there: the phone's own menu only opens straight from a tap
    drawDeed(data, location.host).then(({ blob, preview }) => {
      if (gone) return;
      file = new File([blob], fileName, { type: 'image/png' });
      canShare = !!navigator.canShare?.({ files: [file] });
      shown = preview;
      url = URL.createObjectURL(blob);
    }).catch(() => (failed = true));
    return () => { gone = true; if (url) URL.revokeObjectURL(url); };
  });

  async function share() {
    if (file) await navigator.share({ files: [file] }).catch(() => {}); // closed without choosing: nothing to say
  }
</script>

<Sheet label={t('my_deed.title')} {onclose}>
  <div class="head">
    <h2>{t('my_deed.title')}</h2>
    <button type="button" class="plain x" aria-label={t('common.close')} onclick={onclose}><Icon name="close" size="1.3em" /></button>
  </div>
  {#if url}
    <img src={shown} alt={deedText(data)} />
    <div class="buttons">
      {#if canShare}<button type="button" onclick={share}><Icon name="share" /> {t('profile.share')}</button>{/if}
      <a class="btn" class:secondary={canShare} href={url} download={fileName}><Icon name="download" /> {t('my_deed.save')}</a>
    </div>
    <p class="small muted">{t(data.hidden.includes('numbers') ? 'my_deed.help_hidden' : 'my_deed.help')}</p>
  {:else}
    <p role="status">{t(failed ? 'my_deed.failed' : 'my_deed.drawing')}</p>
  {/if}
</Sheet>

<style>
  .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .head h2, p { margin: 0; }
  .x { flex: none; width: 44px; height: 44px; margin: -8px -8px -8px 0; }
  img { display: block; max-width: 100%; max-height: 62dvh; margin: 0 auto; border-radius: var(--radius-sm); }
  .buttons { display: flex; gap: 10px; }
  .buttons > * { flex: 1; display: inline-flex; align-items: center; justify-content: center; gap: 8px; }
</style>
