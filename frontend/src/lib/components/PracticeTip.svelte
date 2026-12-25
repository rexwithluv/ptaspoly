<script lang="ts">
  /* One piece of advice of the practice game (v3): above the buttons of the turn; on a phone, stuck to
     the bar at the bottom. It is announced, but it never takes the focus away from the game. */
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { TIPS, type Tip } from '$lib/practice';

  let { tip, over = 0, onread, onoff }: { tip: Tip; /** phones: how tall the bar with the main move is, to sit right on it */ over?: number; onread: () => void; onoff: () => void } = $props();
</script>

<section class="card tip" style="--over: {over}px" aria-labelledby="tip-title">
  <div class="top"><Icon name={TIPS[tip]} size="24px" /><h2 id="tip-title">{t(`tip.${tip}`)}</h2><span class="muted">{t('tip.label')}</span></div>
  <p role="status">{t(`tip.${tip}_text`)}</p>
  <div class="row">
    <button class="small" onclick={onread}>{t('tip.ok')}</button>
    <button class="small quiet" onclick={onoff}>{t('tip.off')}</button>
  </div>
</section>

<style>
  .tip { display: grid; gap: 8px; border-color: var(--accent); }
  .top { display: flex; align-items: center; gap: 10px; }
  .top h2 { margin: 0; flex: 1; min-width: 0; font-size: 1.15rem; }
  .top .muted { font-size: 0.85rem; }
  .top :global(svg) { flex: none; }
  p { margin: 0; line-height: 1.45; }
  .row { flex-wrap: wrap; gap: 8px; }
  .row button { margin: 0; }
  @media (max-width: 899px) {
    .tip { position: fixed; z-index: 24; left: 8px; right: 8px; bottom: calc(72px + var(--over) + env(safe-area-inset-bottom)); margin: 0; padding: 12px 14px;
      max-height: calc(100dvh - var(--top-chrome, 72px) - 92px - var(--over)); overflow-y: auto; box-shadow: 0 -2px 16px rgb(0 0 0 / 0.16); }
  }
</style>
