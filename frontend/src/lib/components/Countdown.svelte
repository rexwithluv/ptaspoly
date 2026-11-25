<script lang="ts">
  import { formatDuration } from '$lib/i18n/index.svelte';
  let { deadline }: { deadline: string | null } = $props();
  let now = $state(Date.now());
  $effect(() => {
    const id = setInterval(() => (now = Date.now()), 30_000);
    return () => clearInterval(id);
  });
  const remaining = $derived(deadline ? new Date(deadline + (deadline.endsWith('Z') ? '' : 'Z')).getTime() - now : 0);
</script>

{#if deadline}<span class:urgent={remaining < 3600_000}>{formatDuration(remaining)}</span>{/if}

<style>
  .urgent { color: var(--wine); font-weight: 800; }
</style>
