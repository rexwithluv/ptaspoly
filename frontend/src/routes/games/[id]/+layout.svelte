<script lang="ts">
  import type { Snippet } from 'svelte';
  import { page } from '$app/state';

  // SvelteKit reuses the page when only the game id changes (a rematch, a link between
  // games): remount it so it loads the new game instead of showing the old one
  let { children }: { children: Snippet } = $props();
</script>

{#key page.params.id}
  {@render children()}
{/key}
