<script lang="ts">
  /* Divine pardon: you confess, you pray, and God answers or not. */
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '../Icon.svelte';
  import Frame from './Frame.svelte';
  let { alt }: { alt: string } = $props();
</script>

<Frame title={t('fig.pardon.title')} {alt}>
  <div class="two">
    <div class="pn">
      <p class="line head"><span class="nr">1</span>{t('fig.pardon.confess')}</p>
      <div class="line mid show"><span class="good"><Icon name="check" size="26px" /></span><span class="good"><Icon name="check" size="26px" /></span><span class="bad"><Icon name="close" size="24px" /></span></div>
      <small>{t('fig.pardon.confess_help')}</small>
    </div>
    <div class="pn">
      <p class="line head"><span class="nr">2</span>{t('fig.pardon.pray')}</p>
      <div class="line mid show"><Icon name="pray" size="46px" /></div>
      <small>{t('fig.pardon.pray_help')}</small>
    </div>
  </div>
  <div class="two">
    <div class="pn mid yes"><Icon name="coins" size="34px" /><strong>{t('fig.pardon.yes')}</strong><small>{t('fig.pardon.yes_help')}</small></div>
    <div class="pn mid no"><span class="bad"><Icon name="close" size="34px" /></span><strong>{t('fig.pardon.no')}</strong><small>{t('fig.pardon.no_help')}</small></div>
  </div>
</Frame>

<style>
  .show { min-height: 52px; }
</style>
