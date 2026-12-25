<script lang="ts">
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';

  /** An amount in a trade (money, get-out cards): less, the figure to type, more. With `was`, the one of the offer it answers. */
  let { label, value, max, by, of, was = null, id, set }: {
    label: string; value: number; max: number; by: number; of: string; was?: number | null; id: string; set: (v: number) => void;
  } = $props();
  const clamp = (v: number) => Math.max(0, Math.min(max, Math.round(Number.isFinite(v) ? v : 0)));
</script>

<div class="money">
  <label class="lbl" for={id}>{label}</label>
  <span class="st">
    <button type="button" class="plain" aria-label={t('trade.less', { n: by })} disabled={value <= 0} onclick={() => set(clamp(value - by))}>−</button>
    <input {id} type="number" inputmode="numeric" min="0" {max} step={by} {value}
      onchange={(e) => { const v = clamp(Number(e.currentTarget.value)); set(v); e.currentTarget.value = String(v); }} />
    <button type="button" class="plain" aria-label={t('trade.more', { n: by })} disabled={value >= max} onclick={() => set(clamp(value + by))}>+</button>
  </span>
  {#if was !== null && was !== value}<span class="was"><Icon name="swap" size="1em" />{t('trade.was', { n: was })}</span>
  {:else}<span class="muted small">{of}</span>{/if}
</div>

<style>
  .money { display: flex; align-items: center; gap: 6px 10px; flex-wrap: wrap; }
  .lbl { flex: 1 1 100%; margin: 0; font-weight: 800; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); }
  .st { display: inline-flex; align-items: stretch; border: 1.5px solid var(--line); border-radius: var(--radius-sm, 6px); overflow: hidden; }
  :global(:root[data-skin]) .money .st button { width: 44px; min-height: 44px; display: grid; place-items: center; background: var(--surface-2); color: var(--text); font-size: 1.25rem; font-weight: 800; }
  :global(:root[data-skin]) .money .st button:disabled { opacity: 0.45; }
  .st input { width: 84px; min-height: 44px; margin: 0; border: 0; border-radius: 0; text-align: center; font-family: var(--f-num); font-weight: 800; background: var(--surface); color: var(--text); appearance: textfield; -moz-appearance: textfield; }
  .st input::-webkit-inner-spin-button, .st input::-webkit-outer-spin-button { -webkit-appearance: none; margin: 0; }
  .was { display: inline-flex; align-items: center; gap: 4px; font-size: 0.85rem; font-weight: 800; color: var(--good); }
</style>
