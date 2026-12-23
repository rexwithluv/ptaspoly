<script lang="ts" generics="T extends string">
  /* One of a few options, all in sight: radios drawn as the app's choices (.choice in app.css), each
     with its picture if there is one. The change is told at once; whoever uses it saves it. */
  import type { Snippet } from 'svelte';
  let { label, name, options, value, onchange, hideLabel = false, min = '0px', picture }: {
    label: string; name: string; options: { value: T; label: string }[]; value: T; onchange: (v: T) => void;
    hideLabel?: boolean; /** how wide an option wants to be: they wrap when they do not all fit */ min?: string; picture?: Snippet<[T]>;
  } = $props();
</script>

<fieldset>
  <legend class:vh={hideLabel}>{label}</legend>
  <div class="opts" class:pics={picture} style:--min={min}>
    {#each options as o (o.value)}
      <label class="choice" class:on={value === o.value}>
        <input type="radio" {name} value={o.value} checked={value === o.value} onchange={() => onchange(o.value)} />
        {#if picture}{@render picture(o.value)}{/if}
        <span class="txt">{o.label}</span>
      </label>
    {/each}
  </div>
</fieldset>

<style>
  fieldset { border: 0; padding: 0; margin-inline: 0; margin-bottom: 0; min-width: 0; }
  legend { font-weight: 700; font-size: 0.9rem; padding: 0; margin-bottom: 8px; }
  /* all the same width while they fit in a row, and never narrower than their longest word */
  .opts { display: flex; flex-wrap: wrap; gap: 10px 8px; }
  label { flex: 1 1 var(--min); min-width: min-content; display: grid; gap: 4px; align-content: center; justify-items: center; text-align: center; min-height: 48px; padding: 8px 6px; cursor: pointer; line-height: 1.2; }
  .pics label { padding: 8px 8px 10px; }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
