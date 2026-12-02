<script lang="ts">
  import { squareHints } from '$lib/auction';
  import { loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { CHIP } from '$lib/squares';
  import type { Board, GameState, Participant } from '$lib/types';
  import RichText from './RichText.svelte';

  /** What helps to decide on a free square: buying it, bidding for it or just looking at it. */
  let { board, state, me, squareId, participants, rent = true }: {
    board: Board; state: GameState; me: string | null; squareId: string; participants: Participant[];
    /** also the rent lines (the title deed next to it may already show them) */
    rent?: boolean;
  } = $props();

  const hints = $derived(squareHints(board, state, me, squareId).filter((h) => rent || h.kind === 'you_complete' || h.kind === 'other_completes'));
  const groupName = (id: string) => loc(board.groups.find((g) => g.id === id)?.name);
  const who = (id: string) => participants.find((p) => p.engine_id === id)?.name ?? '—';
  const ICON = { you_complete: 'star', other_completes: 'alert', rent: 'coins', transit: 'train', utility: 'bulb' } as const;
  const text = (h: (typeof hints)[number]) => {
    const sq = CHIP(squareId);
    switch (h.kind) {
      case 'you_complete': return t('hint.you_complete', { sq, group: groupName(h.group) });
      case 'other_completes': return t('hint.other_completes', { sq, group: groupName(h.group), who: who(h.who) });
      case 'rent': return t('hint.rent', { base: h.base, group: h.group });
      case 'transit': return t('hint.transit', { n: h.n, rent: h.rent });
      case 'utility': return t('hint.utility', { n: h.n, mult: h.mult });
    }
  };
</script>

{#if hints.length}
  <ul class="hints">
    {#each hints as h (h.kind)}
      <li class={h.kind}><span class="ic"><Icon name={ICON[h.kind]} /></span><span><RichText text={text(h)} {board} /></span></li>
    {/each}
  </ul>
{/if}

<style>
  .hints { list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; font-size: 0.95rem; }
  .hints li { display: flex; gap: 6px; align-items: flex-start; }
  .ic { flex: none; line-height: 1.2; }
  .you_complete { font-weight: 700; }
  .you_complete .ic { color: var(--good); --icon: var(--good); }
  .other_completes { font-weight: 700; }
  .other_completes .ic { color: var(--bad); --icon: var(--bad); }
  .rent, .transit, .utility { color: var(--muted); }
</style>
