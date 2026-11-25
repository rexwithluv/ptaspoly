<script lang="ts">
  let { name, size = '1.25em', title = '' }: { name: string; size?: string; title?: string } = $props();
</script>

<svg class="icon" width={size} height={size} role={title ? 'img' : undefined} aria-label={title || undefined} aria-hidden={title ? undefined : 'true'}>
  <use href="#i-{name}" />
</svg>

<style>
  .icon { display: inline-block; vertical-align: -0.2em; flex-shrink: 0; }
</style>
