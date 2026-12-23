<script lang="ts">
  import { describeEvent, QUIET_KINDS } from '$lib/events';
  import { t } from '$lib/i18n/index.svelte';
  import type { Board, GameEvent, Participant } from '$lib/types';
  import RichText from './RichText.svelte';
  import Sheet from './Sheet.svelte';

  let { events, board, participants, me, onclose }: {
    events: GameEvent[]; board: Board; participants: Participant[]; me: string | null; onclose: () => void;
  } = $props();
  const MAX = 8;
  const lines = $derived(
    events
      .filter((e) => !QUIET_KINDS.has(e.kind))
      .map((e) => ({ e, text: describeEvent(e, board, participants, me, true) }))
      .filter((x) => x.text)
  );
</script>

<Sheet {onclose} label={t('catchup.title')}>
  <h2>{t('catchup.title')}</h2>
  <ul>
    {#each lines.slice(-MAX) as { e, text } (e.seq)}
      <li class:me={e.player === me || e.data.to === me}><RichText text={text ?? ''} {board} />{#if e.auto}{' '}<span class="badge warn">{t('ev.auto')}</span>{/if}</li>
    {/each}
  </ul>
  {#if lines.length > MAX}<p class="muted small">{t('catchup.more', { n: lines.length - MAX })}</p>{/if}
  <button onclick={onclose}>{t('catchup.ok')}</button>
</Sheet>

<style>
  ul { margin: 0; padding-left: 20px; display: grid; gap: 6px; }
  li.me { font-weight: 800; }
</style>
