<script lang="ts">
  import { loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import type { Board, GameState, Participant } from '$lib/types';
  import ActionButtons from './SquareActions.svelte';
  import Sheet from './Sheet.svelte';
  import SquareHints from './SquareHints.svelte';
  import TitleDeed from './TitleDeed.svelte';

  let { board, state, participants, index, me = null, actions = [], busy = false, preview = false, onact, onclose }: {
    board: Board; state: GameState; participants: Participant[]; index: number;
    /** the «Boards» page (no game): the deed and its price, without owner, hints or actions */
    preview?: boolean;
    /** the reader's engine id: hints about a free square (would it complete a group?) */
    me?: string | null;
    actions?: string[]; busy?: boolean; onact?: (type: string, square: string) => void; onclose: () => void;
  } = $props();

  const square = $derived(board.squares[index]);
  const prop = $derived(state.properties[square.id]);
  const owner = $derived(prop?.owner ? participants.find((p) => p.engine_id === prop.owner) : null);
  const deck = $derived(square.type === 'chance' || square.type === 'community' ? board.decks[square.type] : null);
  const inAuction = $derived(Object.values(state.auctions ?? {}).some((a) => a.square === square.id));
</script>

<Sheet {onclose} label={loc(square.name)}>
  {#if square.price}
    <TitleDeed {board} {square} level={preview ? -1 : (prop?.level ?? -1)} />
    <p class="small">
      {t('game.price', { n: square.price })}{#if !preview} · {owner ? t('game.owner', { name: owner.name }) : t('game.unowned')}{/if}
      {#if prop?.mortgaged} · <strong>{t('game.mortgaged')}</strong>{/if}
      {#if inAuction} · <span class="badge warn"><Icon name="gavel" size="1em" /> {t('auction.title')}</span>{/if}
    </p>
    {#if !prop?.owner && !preview}<SquareHints {board} {state} {me} squareId={square.id} {participants} rent={false} />{/if}
    {#if actions.length && onact}
      <ActionButtons {board} {state} squareId={square.id} {actions} {busy} {onact} />
    {/if}
  {:else}
    <h2 class="row"><Icon name={square.icon ?? 'go'} size="1.4em" />{loc(square.name)}</h2>
    {#if square.type === 'tax'}<p>{t('game.tax', { n: square.amount })}</p>{/if}
    {#if deck}<p class="muted">{loc(deck.name)} · {deck.cards.length}</p>{/if}
  {/if}
  <button class="secondary" onclick={onclose}>{t('common.close')}</button>
</Sheet>
