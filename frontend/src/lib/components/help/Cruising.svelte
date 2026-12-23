<script lang="ts">
  /* How you end up in Cruising and the three ways out. */
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '../Icon.svelte';
  import Square from './Square.svelte';
  import Frame from './Frame.svelte';
  let { alt }: { alt: string } = $props();
</script>

<Frame title={t('fig.cruising.title')} {alt}>
  <div class="three">
    {#each [['taxi', 'square'], ['star', 'card'], ['dice', 'doubles']] as [icon, k] (k)}
      <div class="pn mid"><Icon name={icon} size="28px" /><span>{t(`fig.cruising.${k}`)}</span></div>
    {/each}
  </div>
  <div class="line mid"><span class="dim down"><Icon name="next" size="24px" /></span><Square icon="lamp" /><span class="dim down"><Icon name="next" size="24px" /></span></div>
  <div class="three">
    {#each [['taxi', 'pay'], ['seal', 'use'], ['dice', 'roll']] as [icon, k] (k)}
      <div class="pn mid yes"><Icon name={icon} size="28px" /><strong>{t(`fig.cruising.${k}`)}</strong><small>{t(`fig.cruising.${k}_help`)}</small></div>
    {/each}
  </div>
  <small>{t('fig.cruising.rent')}</small>
</Frame>

<style>
  .down { display: flex; transform: rotate(90deg); }
</style>
