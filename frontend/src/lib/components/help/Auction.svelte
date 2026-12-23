<script lang="ts">
  /* A sealed auction: envelopes first, everything in the open at the end. */
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '../Icon.svelte';
  import Piece from '../Piece.svelte';
  import { ANA, BEA, CRIS, DANI } from './people';
  import Frame from './Frame.svelte';
  let { alt }: { alt: string } = $props();

  const BIDS = $derived([
    { p: BEA, sum: 150, note: t('fig.auction.first') }, { p: CRIS, sum: 150, note: t('fig.auction.later') },
    { p: ANA, sum: 120, note: '' }, { p: DANI, sum: 0, note: '' }
  ]);
</script>

<Frame title={t('fig.auction.title')} {alt}>
  <div class="pn">
    <p class="head">{t('fig.auction.open')}</p>
    <div class="four">
      {#each [ANA, BEA, CRIS, DANI] as p (p.name)}
        <span class="who"><span class="env"></span><span class="line"><Piece piece={p.piece} color={p.color} size={22} ring />{p.name}</span></span>
      {/each}
    </div>
  </div>
  <div class="pn">
    <p class="head">{t('fig.auction.closed')}</p>
    {#each BIDS as b, i (b.p.name)}
      <div class="line bid" class:won={i === 0}>
        <Piece piece={b.p.piece} color={b.p.color} size={26} ring /><strong>{b.p.name}</strong>
        <small>{b.note}</small>
        {#if i === 0}<span class="line good"><Icon name="check" />{t('fig.auction.wins')}</span>{/if}
        <span class="sum">{b.sum ? `${b.sum} ptas` : t('fig.auction.pass')}</span>
      </div>
    {/each}
  </div>
</Frame>

<style>
  .four { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
  .who { display: grid; justify-items: center; gap: 6px; }
  .who .line { gap: 4px; }
  .env { position: relative; width: 46px; height: 32px; border: 2px solid var(--text); border-radius: 3px; background: var(--surface); overflow: hidden; }
  .env::before { content: ''; position: absolute; left: 50%; top: -19px; width: 32px; height: 32px; box-sizing: border-box; border: 2px solid var(--text); background: var(--surface-2); transform: translateX(-50%) rotate(45deg); }
  .env::after { content: ''; position: absolute; left: 50%; top: 9px; width: 9px; height: 9px; border-radius: 50%; background: var(--accent); transform: translateX(-50%); }
  .bid { padding: 0 10px; }
  .bid small { flex: 1; }
  .bid .good { gap: 3px; }
  .won { padding: 6px 8px; border: 2.5px solid var(--good); border-radius: var(--radius-sm); }
  /* on a phone the note of who wins goes under its name, whole */
  @container (max-width: 379px) {
    .won { flex-wrap: wrap; row-gap: 2px; }
    .won small { flex: 1 0 100%; order: 1; padding-left: 34px; }
    .won .good { margin-left: auto; }
  }
  @container (max-width: 300px) {
    .who .line { flex-direction: column; }
    .bid { padding: 0 6px; gap: 6px; }
    .won { padding: 6px; }
  }
</style>
