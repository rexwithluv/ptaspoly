<script lang="ts">
  let { message }: { message: string | null } = $props();
</script>

{#if message}<div class="error" role="alert">{message}</div>{/if}
