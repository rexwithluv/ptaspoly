<script lang="ts">
  import { base } from '$app/paths';
  import Icon from '$lib/components/Icon.svelte';
  import Sheet from '$lib/components/Sheet.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { groupThousands } from '$lib/money';
  import { ruleLines } from '$lib/rules';
  import type { GameState } from '$lib/types';

  /** «Reglas»: what is special about this game, and the way to the full manual. */
  let { rules, turnMinutes, onclose }: { rules: GameState['rules']; turnMinutes: number; onclose: () => void } = $props();
  const lines = $derived(ruleLines(rules, turnMinutes));
  const fmt = (params?: Record<string, number>) =>
    Object.fromEntries(Object.entries(params ?? {}).map(([k, v]) => [k, k === 'n' ? v : groupThousands(v)]));
</script>

<Sheet label={t('rules.title')} {onclose}>
  <h2 class="title">{t('rules.title')}</h2>
  <ul class="rules">
    {#each lines as line (line.key)}
      <li>
        <Icon name={line.icon} size="1.4em" />
        <span><strong>{t(line.key, fmt(line.params))}</strong><span class="muted small">{t(`${line.key}_help`, fmt(line.params))}</span></span>
      </li>
    {/each}
  </ul>
  <p class="muted small rest">{t('rules.rest')}</p>
  <a class="btn secondary manual" href="{base}/help"><Icon name="book" /> {t('rules.manual')}</a>
  <button class="close" onclick={onclose}>{t('common.close')}</button>
</Sheet>

<style>
  .title { margin: 0 0 4px; }
  .rules { list-style: none; margin: 0; padding: 0; }
  .rules li { display: flex; gap: 12px; align-items: flex-start; padding: 10px 0; border-bottom: 1px solid var(--line); }
  .rules li :global(svg) { flex: none; margin-top: 2px; }
  .rules strong { display: block; }
  .rest { margin: 12px 0 8px; }
  .manual { display: inline-flex; align-items: center; gap: 8px; text-decoration: none; }
  .close { display: block; margin-top: 12px; }
</style>
