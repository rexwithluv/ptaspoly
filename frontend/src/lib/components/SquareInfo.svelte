<script lang="ts">
  import { loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { iconOf } from '$lib/icons/square-icon';
  import type { Board, GameState, Participant, Square } from '$lib/types';
  import SquarePeople from './SquarePeople.svelte';

  /** The squares nobody can buy: what happens there, with the amounts of this game, and who is there now. */
  let { board, state, square, participants, me = null, preview = false }: {
    board: Board; state: GameState; square: Square; participants: Participant[]; me?: string | null; preview?: boolean;
  } = $props();

  const index = $derived(board.squares.indexOf(square));
  const jail = $derived(board.squares.find((s) => s.type === 'jail'));
  const deck = $derived(square.type === 'chance' || square.type === 'community' ? board.decks[square.type] : null);
  const short = (s: Square | undefined) => (s ? loc(s.short ?? s.name) : '');
  const what = $derived.by(() => {
    switch (square.type) {
      case 'go': return t('sq.go', { n: state.rules.salary });
      case 'tax': return t('sq.tax', { n: square.amount });
      case 'go_to_jail': return t('sq.go_to_jail', { place: short(jail), go: short(board.squares[0]) });
      case 'jail': return t('sq.jail');
      case 'chance': case 'community': return t('sq.card', { deck: loc(deck?.name), n: deck?.cards.length ?? 0 });
      default: return t('sq.free');
    }
  });
  const out = $derived(square.type === 'jail' ? t('sq.jail_out', { n: state.rules.jail_fine, tries: state.rules.max_jail_attempts }) : null);

  const people = $derived(preview ? [] : state.players.filter((p) => !p.bankrupt).flatMap((p) => {
    const who = participants.find((x) => x.engine_id === p.id);
    return who ? [{ p, who }] : [];
  }));
  const inside = $derived(people.filter(({ p }) => p.in_jail).map(({ p, who }) => ({
    who, note: p.jail_attempts ? t('sq.jail_tries', { n: p.jail_attempts, max: state.rules.max_jail_attempts }) : t('sq.jail_new')
  })));
  const here = $derived(people.filter(({ p }) => p.position === index && !p.in_jail).map(({ who }) => ({ who })));
</script>

<h2 class="row"><Icon name={iconOf(square)} size="1.4em" />{loc(square.name)}</h2>
<p>{what}</p>
{#if !preview && (square.type === 'jail' || square.type === 'go_to_jail')}
  <SquarePeople title={t('game.in_jail')} people={inside} {me} none={t('sq.nobody')} />
{/if}
{#if square.type === 'jail' && !preview}
  <SquarePeople title={t('sq.visiting')} people={here} {me} none={t('sq.nobody')} />
{:else}
  <SquarePeople title={t('sq.here')} people={here} {me} />
{/if}
{#if out}<p class="small">{out}</p>{/if}

<style>
  h2, p { margin: 0; }
</style>
