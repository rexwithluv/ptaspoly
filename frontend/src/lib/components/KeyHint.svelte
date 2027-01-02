<script lang="ts">
  /* The key of a button, inside it: plain and on the right, never a box or a corner (docs/DESIGN.md). Only for the eyes:
     the button says it with aria-keyshortcuts. */
  import { t } from '$lib/i18n/index.svelte';
  let { k }: { k: string } = $props();
  const NAMED = ['Space', 'Enter', 'Escape'];
</script>

<kbd aria-hidden="true">{NAMED.includes(k) ? t(`key.${k}`) : k}</kbd>
