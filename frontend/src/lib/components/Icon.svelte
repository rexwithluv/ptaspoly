<script lang="ts">
  /*
   * An icon from the sprite (lib/icons/IconSprite.svelte), #105. Sized in em so it follows the
   * text. Decorative by default (aria-hidden); give it a `label` when it says something alone.
   */
  let { name, size = '1.1em', label }: { name: string; size?: string; label?: string } = $props();
</script>

{#if label}
  <svg class="icon" style="width:{size};height:{size}" role="img" aria-label={label}><use href="#i-{name}" /></svg>
{:else}
  <svg class="icon" style="width:{size};height:{size}" aria-hidden="true"><use href="#i-{name}" /></svg>
{/if}

<style>
  .icon { display: inline-block; vertical-align: -0.18em; flex: none; color: currentColor; }
</style>
