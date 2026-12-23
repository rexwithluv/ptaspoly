<script lang="ts">
  /*
   * One level more in every street of a group with a single button (#323). If the streets are uneven, it raises
   * the ones behind. All or nothing: when the money or the bank's buildings do not reach, it says why.
   */
  import Icon from '$lib/icons/Icon.svelte';
  import { loc, t } from '$lib/i18n/index.svelte';
  import { groupBuildLabel, groupBuildWhy } from '$lib/groupbuild';
  import { groupColor } from '$lib/squares';
  import type { Board, GroupBuild } from '$lib/types';

  let { board, group, step, named = false, busy = false, onact }: {
    board: Board; group: string; step: GroupBuild; busy?: boolean; onact: (type: string, square: string) => void;
    /** show the group's name, where nothing above says it */
    named?: boolean;
  } = $props();

  const label = $derived(groupBuildLabel(board, group, step));
  const name = $derived(loc(board.groups.find((g) => g.id === group)?.name));
  const why = $derived(groupBuildWhy(step));
  const uid = $props.id();
</script>

<div class="all">
  {#if named}<strong class="name"><i style="--c:{groupColor(board, group)}"></i>{name}</strong>{/if}
  <button aria-label="{t(label.key, label.params)} · {name}" disabled={busy || !!why} aria-describedby={why ? uid : undefined} onclick={() => onact('build_group', step.squares[0])}>{t(label.key, label.params)}</button>
  {#if why}<p class="small" id={uid}><Icon name="alert" size="1em" /> {t(why.key, why.params)}</p>{/if}
</div>

<style>
  .all { display: grid; gap: 4px; }
  .all button { width: 100%; white-space: normal; }
  .name { display: flex; align-items: center; gap: 8px; }
  .name i { width: 10px; height: 14px; border-radius: 2px; background: var(--c); box-shadow: inset 0 0 0 1px rgb(0 0 0 / 0.3); }
  p { margin: 0; }
</style>
