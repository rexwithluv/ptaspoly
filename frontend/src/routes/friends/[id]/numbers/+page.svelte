<script lang="ts">
  import { page } from '$app/state';
  import NumbersPage from '$lib/components/NumbersPage.svelte';
</script>

{#key page.params.id}<NumbersPage path="/friends/{encodeURIComponent(page.params.id ?? '')}/numbers" />{/key}
