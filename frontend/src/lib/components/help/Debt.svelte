<script lang="ts">
  /* A debt you cannot pay with your money: the two ways, and how it can end. */
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '../Icon.svelte';
  import Frame from './Frame.svelte';
  let { alt }: { alt: string } = $props();
</script>

<Frame title={t('fig.debt.title')} {alt}>
  <div class="pn">
    <div class="line apart"><strong>{t('fig.debt.owe')}</strong><span>{t('fig.debt.have')}</span></div>
    <div class="bar"><span></span></div>
  </div>
  <div class="two">
    <div class="pn"><p class="head">{t('debt.tab_me')}</p><small>{t('fig.debt.me')}</small></div>
    <div class="pn"><p class="head">{t('debt.tab_bank')}</p><small>{t('fig.debt.bank')}</small></div>
  </div>
  <small>{t('fig.debt.time')}</small>
  <div class="two">
    <div class="pn mid yes"><span class="good"><Icon name="check" size="28px" /></span><strong>{t('fig.debt.enough')}</strong><small>{t('fig.debt.enough_help')}</small></div>
    <div class="pn mid no"><span class="bad"><Icon name="broke" size="28px" /></span><strong>{t('fig.debt.short')}</strong><small>{t('fig.debt.short_help')}</small></div>
  </div>
</Frame>

<style>
  /* 120 of 300 */
  .bar { height: 16px; border: 1.5px solid var(--text); border-radius: 3px; background: repeating-linear-gradient(45deg, var(--surface) 0 5px, var(--line) 5px 10px); }
  .bar span { display: block; height: 100%; width: 40%; background: var(--good); }
</style>
