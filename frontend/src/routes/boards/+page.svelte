<script lang="ts">
  /* There is no list of boards: each one is looked at while creating a game. Old links land there. */
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { onMount } from 'svelte';

  onMount(() => goto(`${base}/games/new`, { replaceState: true }));
</script>
