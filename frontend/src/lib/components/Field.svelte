<script lang="ts" module>
  export type FieldAttrs = { id: string; 'aria-invalid': 'true' | undefined; 'aria-describedby': string | undefined };
</script>

<script lang="ts">
  import type { Snippet } from 'svelte';
  import Icon from '$lib/icons/Icon.svelte';

  /** A field with its name, its help and its error right under it. The control goes inside, with what it is given. */
  let { label, help = null, error = null, children, after }: {
    label: string; help?: string | null; error?: string | null; children: Snippet<[FieldAttrs]>; after?: Snippet;
  } = $props();
  const id = `field-${Math.random().toString(36).slice(2, 9)}`;
  const described = $derived([error && `${id}-error`, help && `${id}-help`].filter(Boolean).join(' ') || undefined);
</script>

<div class="field" class:bad={error}>
  <label for={id}>{label}</label>
  {@render children({ id, 'aria-invalid': error ? 'true' : undefined, 'aria-describedby': described })}
  {#if error}<p class="problem small" id="{id}-error"><Icon name="alert" size="1.1em" />{error}</p>{/if}
  {#if help}<p class="muted small" id="{id}-help">{help}</p>{/if}
  {@render after?.()}
</div>

<style>
  .field { display: grid; gap: 4px; }
  .field p { margin: 0; }
  .problem { display: flex; gap: 6px; align-items: flex-start; color: var(--bad); font-weight: 700; }
  .problem :global(.icon) { margin-top: 0.15em; }
  .bad :global([aria-invalid='true']) { border-color: var(--bad); box-shadow: 0 0 0 1px var(--bad); }
</style>
