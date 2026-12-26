<script lang="ts">
  import { loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { groupColor } from '$lib/squares';
  import Piece from './Piece.svelte';
  import type { Board, GameState, GroupBuild, Participant } from '$lib/types';
  import GroupBuildButton from './GroupBuild.svelte';
  import ActionButtons from './SquareActions.svelte';
  import Sheet from './Sheet.svelte';
  import SquareHints from './SquareHints.svelte';
  import SquareInfo from './SquareInfo.svelte';
  import SquarePeople from './SquarePeople.svelte';
  import TitleDeed from './TitleDeed.svelte';

  let { board, state, participants, index, me = null, actions = [], groupBuild, busy = false, preview = false, onact, onclose }: {
    board: Board; state: GameState; participants: Participant[]; index: number;
    /** the «Boards» page (no game): the deed and its price, without owner, hints or actions */
    preview?: boolean;
    /** the reader's engine id: hints about a free square (would it complete a group?) */
    me?: string | null;
    actions?: string[]; groupBuild?: GroupBuild; busy?: boolean; onact?: (type: string, square: string) => void; onclose: () => void;
  } = $props();

  const square = $derived(board.squares[index]);
  const prop = $derived(state.properties[square.id]);
  const owner = $derived(prop?.owner ? participants.find((p) => p.engine_id === prop.owner) : null);
  /** who has each street of this colour group, and whether one person has them all (tapping a street, #183) */
  const group = $derived(square.group ? board.groups.find((g) => g.id === square.group) ?? null : null);
  const groupStreets = $derived(group ? board.squares.filter((s) => s.type === 'street' && s.group === group.id) : []);
  const ownerOf = (id: string) => {
    const o = state.properties[id]?.owner;
    return o ? participants.find((p) => p.engine_id === o) ?? null : null;
  };
  const whole = $derived.by(() => {
    const owners = new Set(groupStreets.map((s) => state.properties[s.id]?.owner ?? null));
    const [only] = owners;
    return owners.size === 1 && only ? participants.find((p) => p.engine_id === only) ?? null : null;
  });
  /** who has their token here now */
  const here = $derived(preview ? [] : state.players.filter((p) => !p.bankrupt && p.position === index)
    .flatMap((p) => participants.filter((x) => x.engine_id === p.id).map((who) => ({ who }))));
  const inAuction = $derived(Object.values(state.auctions ?? {}).some((a) => a.square === square.id));
</script>

<Sheet {onclose} label={loc(square.name)}>
  {#if square.price}
    <TitleDeed {board} {square} level={preview ? -1 : (prop?.level ?? -1)} />
    <p class="small">
      {t('game.price', { n: square.price })}{#if !preview}{' · '}{owner ? t('game.owner', { name: owner.name }) : t('game.unowned')}{/if}
      {#if prop?.mortgaged}{' · '}<strong>{t('game.mortgaged')}</strong>{/if}
      {#if inAuction}{' · '}<span class="badge warn"><Icon name="gavel" size="1em" /> {t('auction.title')}</span>{/if}
    </p>
    {#if group && !preview && groupStreets.length > 1}
      <section class="group" aria-labelledby="group-{group.id}">
        <h3 id="group-{group.id}"><i style="--c:{groupColor(board, group.id)}"></i>{loc(group.name)}</h3>
        <ul>
          {#each groupStreets as st (st.id)}
            {@const who = ownerOf(st.id)}
            <li class:here={st.id === square.id}>
              <span class="street">{loc(st.name)}</span>
              {#if who}
                <span class="who"><Piece piece={who.piece} color={who.color} size={18} />{who.engine_id === me ? t('common.you') : who.name}{#if state.properties[st.id]?.mortgaged}<span class="muted"> · {t('game.mortgaged')}</span>{/if}</span>
              {:else}
                <span class="who muted">{t('game.unowned')}</span>
              {/if}
            </li>
          {/each}
        </ul>
        {#if whole}<p class="whole"><Icon name="check" size="1em" />{whole.engine_id === me ? t('sheet.group_whole.you') : t('sheet.group_whole', { name: whole.name })}</p>{/if}
      </section>
    {/if}
    <SquarePeople title={t('sq.here')} people={here} {me} />
    {#if !prop?.owner && !preview}<SquareHints {board} {state} {me} squareId={square.id} {participants} rent={false} />{/if}
    {#if actions.length && onact}
      <ActionButtons {board} {state} squareId={square.id} {actions} {busy} {onact} />
    {/if}
    {#if groupBuild && square.group && onact}
      <GroupBuildButton {board} group={square.group} step={groupBuild} {busy} {onact} />
    {/if}
  {:else}
    <SquareInfo {board} {state} {square} {participants} {me} {preview} />
  {/if}
  <button class="secondary" onclick={onclose}>{t('common.close')}</button>
</Sheet>

<style>
  .group { display: grid; gap: 6px; margin: 4px 0 8px; padding: 10px; border: 1px solid var(--line); border-radius: var(--radius-sm, 6px); background: var(--surface-2); }
  .group h3 { margin: 0; font-size: 0.95rem; display: flex; align-items: center; gap: 6px; }
  .group h3 i { width: 10px; height: 14px; border-radius: 2px; background: var(--c); box-shadow: inset 0 0 0 1px rgb(0 0 0 / 0.3); }
  .group ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; }
  .group li { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 0.9rem; }
  .group li.here .street { font-weight: 800; text-decoration: underline; text-underline-offset: 3px; }
  .who { display: inline-flex; align-items: center; gap: 5px; font-weight: 700; text-align: right; }
  .whole { margin: 2px 0 0; display: flex; align-items: center; gap: 6px; font-weight: 800; color: var(--good); }
</style>
