<script lang="ts">
  /*
   * A link to pass on (#154): the link in a read-only box with its visible label, a Copiar button
   * that says «¡Copiado!» for a moment (announced), and Compartir on phones that can share.
   * `autocopy`: created right after the click that made the link, it copies it straight away and
   * says so in a toast; if the browser does not let it, the button is still there.
   */
  import { onMount } from 'svelte';
  import Icon from '$lib/components/Icon.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { toast } from '$lib/toast.svelte';

  let { value, label, hideLabel = false, autocopy = false, title }: {
    value: string; label: string; hideLabel?: boolean; autocopy?: boolean; title?: string;
  } = $props();

  const id = `copy-${Math.random().toString(36).slice(2, 9)}`;
  let input = $state<HTMLInputElement>();
  let copied = $state(false);
  let canShare = $state(false);
  let timer: ReturnType<typeof setTimeout> | undefined;

  async function write(): Promise<boolean> {
    try {
      await navigator.clipboard.writeText(value);
      return true;
    } catch {
      // older browsers or a page without permission: copy the selected text the old way
      input?.select();
      try { return document.execCommand('copy'); } catch { return false; }
    }
  }
  async function copy() {
    if (!(await write())) { input?.select(); return; }
    copied = true;
    clearTimeout(timer);
    timer = setTimeout(() => (copied = false), 2500);
  }
  async function share() {
    try { await navigator.share({ title, url: value }); } catch { /* closed by the person */ }
  }

  onMount(() => {
    canShare = typeof navigator.share === 'function' && matchMedia('(pointer: coarse)').matches;
    if (autocopy) navigator.clipboard?.writeText(value).then(() => toast(t('common.link_copied'), 'good'), () => {});
    return () => clearTimeout(timer);
  });
</script>

<div class="copylink">
  <label for={id} class={hideLabel ? 'hidden' : 'small'}>{label}</label>
  <div class="line">
    <input {id} bind:this={input} readonly {value} onfocus={(e) => e.currentTarget.select()} />
    <button type="button" class="small" onclick={copy}><Icon name={copied ? 'check' : 'copy'} />{copied ? t('common.copied') : t('common.copy')}</button>
    {#if canShare}<button type="button" class="small secondary" onclick={share}><Icon name="share" />{t('common.share')}</button>{/if}
  </div>
  <span class="hidden" role="status">{copied ? t('common.copied') : ''}</span>
</div>

<style>
  .copylink { display: grid; gap: 6px; min-width: 0; }
  .line { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .line input { flex: 1 1 14rem; min-width: 0; }
  .line button { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
  .hidden { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
