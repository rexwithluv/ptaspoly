<script lang="ts">
  /* A setting that is on or off: the box on the left, its name and a short sentence under it. */
  let { label, help, checked, onchange }: { label: string; help?: string; checked: boolean; onchange: (on: boolean) => void } = $props();
  const id = `check-${Math.random().toString(36).slice(2, 9)}`;
</script>

<label class="checkrow">
  <input type="checkbox" {checked} onchange={(e) => onchange(e.currentTarget.checked)} aria-labelledby="{id}-l" aria-describedby={help ? `${id}-h` : undefined} />
  <span class="what"><span id="{id}-l">{label}</span>{#if help}<span class="small muted" id="{id}-h">{help}</span>{/if}</span>
</label>

<style>
  .checkrow { display: flex; align-items: flex-start; gap: 12px; min-height: 44px; padding: 4px 0; cursor: pointer; }
  .checkrow input { flex: none; width: 24px; height: 24px; margin: 0; }
  .what { display: grid; gap: 2px; min-width: 0; padding-top: 1px; }
  .muted { font-weight: 400; }
</style>
