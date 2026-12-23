<script lang="ts">
  /* A trade: each side gives something, and the other has two days to answer. */
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '../Icon.svelte';
  import Piece from '../Piece.svelte';
  import Square from './Square.svelte';
  import { ANA, BEA } from './people';
  import Frame from './Frame.svelte';
  let { alt }: { alt: string } = $props();
</script>

<Frame title={t('fig.trade.title')} {alt}>
  <div class="deal">
    <div class="pn mid"><Piece piece={ANA.piece} color={ANA.color} size={34} ring /><strong>{t('fig.trade.gives', { name: ANA.name })}</strong><span class="what"><Square name="Tide" /></span><small>{t('fig.trade.street')}</small></div>
    <span class="dim"><Icon name="swap" size="28px" /></span>
    <div class="pn mid"><Piece piece={BEA.piece} color={BEA.color} size={34} ring /><strong>{t('fig.trade.gives', { name: BEA.name })}</strong><span class="what sum">180 ptas</span><small>{t('fig.trade.money')}</small></div>
  </div>
  <div class="pn">
    <p class="head">{t('fig.trade.answer', { name: BEA.name })}</p>
    <div class="three">
      {#each [['check', 'trade.accept'], ['swap', 'trade.counter'], ['close', 'trade.reject']] as [icon, k] (k)}
        <span class="choice-of"><Icon name={icon} size="24px" /><strong>{t(k)}</strong></span>
      {/each}
    </div>
  </div>
</Frame>

<style>
  .deal { display: grid; grid-template-columns: minmax(0, 1fr) 28px minmax(0, 1fr); align-items: center; gap: 6px; }
  .what { height: 62px; display: grid; place-items: center; }
  .what.sum { font-size: 1.4rem; }
  .choice-of { display: grid; justify-items: center; gap: 3px; text-align: center; font-size: 0.95rem; min-width: 0; }
  @container (max-width: 379px) { .choice-of { font-size: 0.85rem; } }
  @container (max-width: 300px) { .deal { grid-template-columns: minmax(0, 1fr) 20px minmax(0, 1fr); gap: 4px; } .deal > .dim { zoom: 0.7; } .what.sum { font-size: 1.1rem; } .choice-of { font-size: 0.78rem; } }
</style>
