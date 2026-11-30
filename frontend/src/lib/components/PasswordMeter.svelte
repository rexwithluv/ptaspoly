<script lang="ts">
  import { t } from '$lib/i18n/index.svelte';
  import { passwordStrength } from '$lib/password';

  /* Strength hint under a new-password field (#79); announced politely, never blocks the form. */
  let { password, id }: { password: string; id?: string } = $props();
  const strength = $derived(passwordStrength(password));
  const level = $derived({ short: 0, weak: 1, ok: 2, strong: 3 }[strength]);
</script>

{#if password}
  <span class="meter" {id} aria-live="polite">
    <span class="bars" aria-hidden="true">{#each [1, 2, 3] as i (i)}<i class:on={level >= i} data-level={level}></i>{/each}</span>
    <span class="small">{t(`pw.${strength}`)}</span>
  </span>
{/if}

<style>
  .meter { display: flex; align-items: center; gap: 8px; margin-top: 6px; font-weight: 400; }
  .bars { display: inline-flex; gap: 3px; }
  i { width: 22px; height: 6px; border-radius: 3px; background: var(--line); }
  i.on[data-level='1'] { background: var(--bad); }
  i.on[data-level='2'] { background: var(--warn, #b7791f); }
  i.on[data-level='3'] { background: var(--good); }
</style>
