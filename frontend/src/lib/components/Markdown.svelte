<script lang="ts">
  import { marked } from 'marked';
  import DOMPurify from 'dompurify';
  let { source }: { source: string } = $props();
  const html = $derived(DOMPurify.sanitize(marked.parse(source, { async: false }) as string));
</script>

<div class="md">{@html html}</div>

<style>
  .md :global(table) { border-collapse: collapse; width: 100%; font-size: 0.9rem; display: block; overflow-x: auto; }
  .md :global(th), .md :global(td) { border: 1px solid var(--border); padding: 6px 8px; text-align: left; vertical-align: top; }
  .md :global(h1) { font-size: 1.5rem; }
  .md :global(h2) { font-size: 1.15rem; margin-top: 1.2em; }
</style>
