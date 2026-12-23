<script lang="ts">
  /* The game screen on a phone, with its three parts numbered. */
  import { t } from '$lib/i18n/index.svelte';
  import BoardPreview from '../BoardPreview.svelte';
  import Icon from '../Icon.svelte';
  import Piece from '../Piece.svelte';
  import { ANA, BEA } from './people';
  import Frame from './Frame.svelte';
  let { alt }: { alt: string } = $props();

  // a board like the real ones: which of the eight colours each square has, if any
  const squares = [...'.1.1..2.22.3.33.4.44.5.55.66.6.77.7..8.8'].map((g) => ({ type: g === '.' ? 'tax' : 'street', group: g === '.' ? null : g, name: {} }));
  const groups = [...'12345678'].map((id) => ({ id, color: 'var(--muted)' }));
</script>

<Frame title={t('fig.phone.title')} {alt}>
  <div class="split">
    <div class="phone">
      <div class="line cash"><span class="nr">1</span>{#each [[ANA, '1.273'], [BEA, '1.485']] as const as [p, cash] (p.name)}<span class="line"><Piece piece={p.piece} color={p.color} size={18} ring />{cash}</span>{/each}</div>
      <div class="board"><BoardPreview {squares} {groups} emblem="church" /></div>
      <div class="dock">
        <span class="line"><span class="nr">2</span><span class="key main">{t('game.roll')}</span></span>
        <span class="line"><span class="nr">3</span><span class="tabs">{#each ['board', 'house', 'swap', 'chat'] as i, k (i)}<span><Icon name={i} size="18px" />{#if k === 0}<i></i>{/if}</span>{/each}</span></span>
      </div>
    </div>
    <div class="legend">
      {#each ['cash', 'play', 'tabs'] as k, i (k)}
        <span class="line"><span class="nr">{i + 1}</span><span><strong>{t(`fig.phone.${k}`)}</strong><br /><small>{t(`fig.phone.${k}_help`)}</small></span></span>
      {/each}
    </div>
  </div>
</Frame>

<style>
  .split { display: grid; grid-template-columns: 156px minmax(0, 1fr); gap: 14px; }
  .phone { border: 2.5px solid var(--text); border-radius: 16px; background: var(--bg); padding-top: 8px; overflow: hidden; display: grid; gap: 7px; justify-items: center; }
  .cash { gap: 5px; font-size: 0.82rem; font-weight: 700; }
  .cash .line { gap: 3px; }
  .phone .nr { width: 20px; height: 20px; font-size: 0.8rem; }
  .board { width: 118px; }
  .dock { width: 100%; padding: 6px; display: grid; gap: 6px; background: var(--surface); border-top: 2px solid var(--text); }
  .dock .line { gap: 6px; }
  .dock .key { flex: 1; font-size: 0.74rem; padding: 4px; }
  .tabs { flex: 1; display: flex; justify-content: space-around; }
  .tabs span { position: relative; display: flex; }
  .tabs i { position: absolute; right: -6px; top: -4px; width: 9px; height: 9px; border-radius: 50%; background: var(--accent); border: 1.5px solid var(--surface); }
  .legend { display: grid; gap: 9px; align-content: center; }
  @container (max-width: 300px) { .split { grid-template-columns: minmax(0, 1fr); } .phone { width: 180px; justify-self: center; } }
  .legend > .line { align-items: flex-start; }
</style>
