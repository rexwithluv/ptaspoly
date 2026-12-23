<script lang="ts">
  /* The four steps of a turn. */
  import { t } from '$lib/i18n/index.svelte';
  import Piece from '../Piece.svelte';
  import Square from './Square.svelte';
  import { ANA } from './people';
  import Frame from './Frame.svelte';
  let { alt }: { alt: string } = $props();
</script>

<Frame title={t('fig.turn.title')} {alt}>
  <div class="two">
    <div class="pn">
      <p class="line head"><span class="nr">1</span>{t('fig.turn.roll')}</p>
      <div class="line mid show">
        {#each [[1, 5, 9], [1, 3, 7, 9]] as pips, k (k)}
          <span class="die" class:right={k}>{#each { length: 9 }, i (i)}<i class:pip={pips.includes(i + 1)}></i>{/each}</span>
        {/each}
      </div>
      <small>{t('fig.turn.roll_help')}</small>
    </div>
    <div class="pn">
      <p class="line head"><span class="nr">2</span>{t('fig.turn.move')}</p>
      <div class="line mid show"><span class="strip"><Square icon="go" /><Square name="Tide"><Piece piece={ANA.piece} color={ANA.color} size={28} ring /></Square><Square icon="chest" /></span></div>
      <small>{t('fig.turn.move_help')}</small>
    </div>
    <div class="pn">
      <p class="line head"><span class="nr">3</span>{t('fig.turn.free')}</p>
      <div class="show stack"><span class="key main">{t('fig.turn.buy')}</span><span class="key">{t('game.auction_it')}</span></div>
      <small>{t('fig.turn.free_help')}</small>
    </div>
    <div class="pn">
      <p class="line head"><span class="nr">4</span>{t('fig.turn.end')}</p>
      <div class="show stack"><span class="key main">{t('game.end_turn')}</span></div>
      <small>{t('fig.turn.end_help')}</small>
    </div>
  </div>
</Frame>

<style>
  .show { min-height: 76px; }
  .stack { display: grid; gap: 6px; align-content: center; justify-items: center; }
  .strip { display: flex; zoom: 0.82; }
  @container (max-width: 379px) { .strip { zoom: 0.7; } }
  @container (max-width: 300px) { .strip { zoom: 0.58; } }
  .die {
    width: 38px; height: 38px; padding: 5px; display: grid; grid-template: repeat(3, 1fr) / repeat(3, 1fr); transform: rotate(-8deg);
    background: var(--die-face); border: 2px solid var(--die-line); border-radius: 7px;
  }
  .die.right { transform: rotate(7deg); }
  .pip { width: 7px; height: 7px; border-radius: 50%; background: var(--die-pip); place-self: center; }
</style>
