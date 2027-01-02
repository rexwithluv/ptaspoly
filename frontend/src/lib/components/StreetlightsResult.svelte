<script lang="ts">
  /* How your «Noche de farolas» went: a client paid (the beating of a ruined player is told by
     BankruptNotice), or, out by choice, a client paid or you got a beating (and maybe robbed). */
  import { onMount } from 'svelte';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { play } from '$lib/sound';
  import { ui } from '$lib/theme.svelte';
  import KeyHint from './KeyHint.svelte';

  type Outcome = 'generous' | 'vip' | 'fair' | 'beaten' | 'robbed';
  let { outcome, tip, free = false, amount = 0, lost = 0, mortgaged = 0, onclose }: {
    outcome: Outcome; tip: number; free?: boolean; amount?: number; lost?: number; mortgaged?: number; onclose: () => void;
  } = $props();
  const ICON = { generous: 'client', vip: 'vip', fair: 'client-fair', beaten: 'beaten', robbed: 'beaten' } as const;
  const bad = $derived(outcome === 'beaten' || outcome === 'robbed');
  const key = $derived(free ? `lamps.free.${outcome}` : `lamps.${outcome}`);
  let ok: HTMLButtonElement;
  onMount(() => {
    play(bad || outcome === 'fair' ? 'stamp' : 'coin');
    ok?.focus();
  });
</script>

<div class="overlay" role="dialog" aria-modal="true" aria-labelledby="lamps-result-title" tabindex="-1" onkeydown={(e) => e.key === 'Escape' && onclose()}>
  <div class="card dialog stack result" class:bad>
    <Icon name={ICON[outcome]} size="6em" />
    <h2 id="lamps-result-title">{t(`${key}.title`)}</h2>
    <p>{t(`${key}.body`, { tip, amount, lost, n: mortgaged })}</p>
    <button bind:this={ok} onclick={onclose}>{t('common.ok')}{#if ui.shortcuts}<KeyHint k="Space" />{/if}</button>
  </div>
</div>

<style>
  .overlay { position: fixed; inset: 0; z-index: 60; background: var(--scrim); display: grid; place-items: center; padding: 16px; }
  .result { max-width: 380px; width: 100%; justify-items: center; text-align: center; border-left: 6px solid var(--icon-2); }
  .result.bad { border-left-color: var(--bad); }
  .result h2, .result p { margin: 0; }
</style>
