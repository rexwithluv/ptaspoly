<script lang="ts">
  /* The prizes of a finished game (v3): who stood out, and for what. */
  import { boardVoice, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { jailName, prizes } from '$lib/prizes';
  import type { Board, Game, GameStats } from '$lib/types';
  import Piece from './Piece.svelte';

  let { game, board, stats }: { game: Game; board: Board; stats: GameStats } = $props();
  const jail = $derived(jailName(board));
  const voice = $derived(boardVoice(board));
  const list = $derived(prizes(stats, board).flatMap((z) => {
    const p = game.participants.find((x) => x.id === z.player);
    return p ? [{ ...z, p }] : [];
  }));
</script>

{#if list.length}
  <section class="card" aria-labelledby="h-prizes">
    <h2 id="h-prizes"><Icon name="trophy" size="1.3em" /> {t('gs.prizes')}</h2>
    <ul>
      {#each list as z (z.key)}
        <li>
          <span class="medal" aria-hidden="true"><Icon name={z.icon} size="26px" /></span>
          <span class="what"><b>{t(`prize.${z.key}`, { voice })}</b><span>{t(`prize.${z.key}.why`, { n: z.n, sq: jail })}</span></span>
          <span class="who"><Piece piece={z.p.piece} color={z.p.color} size={30} /><b>{z.p.name}{#if z.p.is_me}{` (${t('common.you')})`}{/if}</b></span>
        </li>
      {/each}
    </ul>
  </section>
{/if}

<style>
  h2 { display: flex; align-items: center; gap: 10px; margin: 0 0 12px; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr)); gap: 8px; }
  li { display: flex; align-items: center; gap: 10px; padding: 8px 10px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-2); }
  .medal { flex: none; display: grid; place-items: center; width: 44px; height: 44px; border-radius: 50%; border: 2px solid var(--accent); background: var(--surface); --sq-bg: var(--surface); }
  .what { flex: 1; min-width: 0; display: grid; line-height: 1.25; }
  .what span { font-size: 0.92rem; }
  .who { flex: none; max-width: 5.6rem; display: grid; justify-items: center; font-size: 0.85rem; line-height: 1.2; text-align: center; overflow-wrap: anywhere; }
</style>
