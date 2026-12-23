<script lang="ts">
  /* The night of the street lamps: three to choose from, and what may be behind each. */
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '../Icon.svelte';
  import Frame from './Frame.svelte';
  let { alt }: { alt: string } = $props();
</script>

<Frame title={t('fig.lamps.title')} {alt}>
  <div class="three">
    {#each { length: 3 }, i (i)}<div class="pn mid"><Icon name="lamp" size="44px" /><span class="sum">?</span></div>{/each}
  </div>
  <small>{t('fig.lamps.help')}</small>
  <div class="three">
    {#each [['client', 'generous'], ['client-fair', 'fair'], ['beaten', 'beaten']] as [icon, k] (k)}
      <div class="pn mid {k === 'beaten' ? 'no' : 'yes'}"><Icon name={icon} size="40px" /><strong>{t(`fig.lamps.${k}`)}</strong><small>{t(`fig.lamps.${k}_help`)}</small></div>
    {/each}
  </div>
</Frame>
