<script lang="ts">
  /* A colour group: what the rent does, and building evenly. */
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '../Icon.svelte';
  import Square from './Square.svelte';
  import { ANA } from './people';
  import Frame from './Frame.svelte';
  let { alt }: { alt: string } = $props();

  // the brown streets of Diócesis Tui-Vigo, with their real rents (config/boards/default.yaml)
  const STREETS = ['Corredoira', 'Tide', 'Concello'];
  const CASES = [
    { key: 'one', rent: 8, houses: 0, all: false },
    { key: 'whole', rent: 16, houses: 0, all: true },
    { key: 'built', rent: 40, houses: 1, all: true }
  ];
</script>

<Frame title={t('fig.group.title')} {alt}>
  {#each CASES as c (c.key)}
    <div class="pn">
      <p class="head">{t(`fig.group.${c.key}`)}</p>
      <div class="line apart">
        <span class="strip">{#each STREETS as s, i (s)}<Square name={s} houses={c.houses} owner={c.all || i === 0 ? ANA.color : undefined} />{/each}</span>
        <span class="rent"><span class="sum">{c.rent} ptas</span><small>{t(c.key === 'whole' ? 'fig.group.double' : 'fig.group.rent')}</small></span>
      </div>
    </div>
  {/each}
  <div class="two">
    <div class="pn mid"><span class="strip"><Square name="Tide" houses={1} /><Square name="Concello" houses={1} /></span><span class="line good"><Icon name="check" />{t('fig.group.even')}</span></div>
    <div class="pn mid"><span class="strip"><Square name="Tide" houses={2} /><Square name="Concello" /></span><span class="line bad"><Icon name="close" />{t('fig.group.uneven')}</span></div>
  </div>
  <div class="pn">
    <div class="line mid church"><span>{#each { length: 4 }, i (i)}<Icon name="house" size="22px" />{/each}</span><span class="dim"><Icon name="next" size="20px" /></span><Icon name="church" size="32px" /><strong>{t('fig.group.church')}</strong></div>
  </div>
</Frame>

<style>
  .strip { display: flex; }
  @container (max-width: 300px) { .strip { zoom: 0.8; } }
  .rent { display: grid; text-align: right; }
  .church { flex-wrap: wrap; }
  .church > :global(svg), .church span:first-child { color: var(--icon); }
</style>
