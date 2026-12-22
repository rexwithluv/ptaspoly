<script lang="ts">
  import { marked } from 'marked';
  import DOMPurify from 'dompurify';
  let { source }: { source: string } = $props();
  const html = $derived(DOMPurify.sanitize(marked.parse(source, { async: false }) as string));
</script>

<div class="md">{@html html}</div>

<style>
  /* tables fit the width of a phone: long words and code break instead of hiding columns */
  .md :global(table) { border-collapse: collapse; width: 100%; font-size: 0.9rem; table-layout: fixed; }
  .md :global(th), .md :global(td) { border: 1px solid var(--border); padding: 6px 8px; text-align: left; vertical-align: top; overflow-wrap: anywhere; hyphens: auto; }
  .md :global(td code) { white-space: normal; overflow-wrap: anywhere; hyphens: none; font-size: 0.85em; }
  /* long addresses and links (an e-mail in code, a URL) break too instead of scrolling the page sideways */
  .md { overflow-wrap: anywhere; }
  .md :global(code) { white-space: normal; overflow-wrap: anywhere; hyphens: none; }
  .md :global(h1) { font-size: 1.5rem; }
  .md :global(h2) { font-size: 1.15rem; margin-top: 1.2em; }
  /* manual diagrams: drawn on their own light card, so they read the same in every theme */
  .md :global(img) { display: block; max-width: 100%; height: auto; border-radius: 14px; margin: 12px 0 16px; }
</style>
