<script lang="ts">
  import { loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import type { TradeHint } from '$lib/trade';

  /** What a trade does to the colour groups, in words and with an icon. */
  let { hints, other }: { hints: TradeHint[]; other: string } = $props();
</script>

{#each hints as h (h.kind + h.group.id)}
  <p class="hint" class:good={h.kind === 'you_complete'}>
    <Icon name={h.kind === 'you_complete' ? 'check' : 'alert'} />
    {t(`trade.hint.${h.kind}`, { group: loc(h.group.name), name: other })}
  </p>
{/each}

<style>
  .hint { display: flex; align-items: center; gap: 6px; margin: 0; font-weight: 700; font-size: 0.88rem; color: var(--bad); }
  .hint.good { color: var(--good); }
</style>
