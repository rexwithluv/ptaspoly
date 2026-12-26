<script lang="ts">
  /* How far along something is, as a bar. The numbers are always written beside it. */
  let { value, goal }: { value: number; goal: number } = $props();
</script>

<span class="track" aria-hidden="true"><i style="width: {Math.min(100, (value / goal) * 100)}%"></i></span>

<style>
  .track { display: block; height: 11px; border: 1.5px solid var(--text); border-radius: var(--radius-tag, 3px); overflow: hidden; background: var(--surface); }
  i { display: block; height: 100%; background: var(--accent); }
</style>
