<script lang="ts">
  /* A small picture of each box to write in the chat (Ajustes: «Caja para escribir en el chat»),
     drawn with the same colours as the real one in Wall.svelte. Only a picture: aria-hidden. */
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';

  let { kind }: { kind: 'bar' | 'card' } = $props();
</script>

<span class="mini" class:bar={kind === 'bar'} class:cardbox={kind === 'card'} aria-hidden="true">
  <span class="msgs"><span class="msg"></span><span class="msg short"></span></span>
  {#if kind === 'card'}
    <span class="box">
      <span class="head"><Icon name="chat" size="1em" /> {t('wall.card_head')}</span>
      <span class="row"><span class="field tall"></span><span class="send">{t('wall.send')}</span></span>
    </span>
  {:else}
    <span class="box">
      <span class="row"><span class="dot"></span><span class="field"></span><span class="send round"><Icon name="next" size="0.9em" /></span></span>
    </span>
  {/if}
</span>

<style>
  .mini { display: grid; gap: 6px; width: 100%; padding: 8px; border: 1.5px solid var(--line); border-radius: var(--radius-sm); background: var(--surface);
    font-size: 0.72rem; line-height: 1.2; pointer-events: none; }
  .msgs { display: grid; gap: 4px; }
  .msg { display: block; height: 8px; width: 80%; border-radius: 4px; background: var(--surface-2); border: 1px solid var(--line); }
  .msg.short { width: 55%; }
  .box { display: grid; }
  .row { display: flex; align-items: center; gap: 6px; }
  .field { flex: 1; height: 18px; border-radius: 6px; background: var(--surface); border: 1.5px solid var(--board-line, var(--line)); }
  .field.tall { height: 28px; }
  .send { flex: none; display: inline-flex; align-items: center; justify-content: center; padding: 3px 8px; border-radius: 6px; background: var(--accent); color: var(--accent-ink); font-weight: 700; }
  .send.round { width: 22px; height: 22px; padding: 0; border-radius: 50%; }
  .dot { flex: none; width: 16px; height: 16px; border-radius: 50%; background: var(--icon-2); border: 1.5px solid var(--board-line, var(--line)); }
  .bar .box { margin: 0 -8px -8px; padding: 6px 8px 8px; background: var(--surface-2); border-top: 2px solid var(--board-line, var(--line)); border-radius: 0 0 var(--radius-sm) var(--radius-sm); }
  .cardbox .box { border: 2px solid var(--board-line, var(--line)); border-radius: 8px; box-shadow: 2px 2px 0 var(--board-line, var(--line)); overflow: hidden; }
  .cardbox .head { display: flex; align-items: center; gap: 4px; background: var(--accent); color: var(--accent-ink); padding: 3px 8px; font-weight: 700; }
  .cardbox .row { align-items: flex-end; padding: 6px 8px; }
</style>
