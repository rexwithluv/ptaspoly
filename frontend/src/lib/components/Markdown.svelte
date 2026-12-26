<script lang="ts">
  import { marked, type Token } from 'marked';
  import DOMPurify from 'dompurify';
  import { FIGURES, sections } from './help/figures';
  let { source }: { source: string } = $props();
  // an address written bare (www.aepd.es) becomes a link to http://: to https://, like every other
  const secure = (token: Token) => { if (token.type === 'link' && token.raw.startsWith('www.')) token.href = `https://${token.raw}`; };
  const toHtml = (md: string) => DOMPurify.sanitize(marked.parse(md, { async: false, walkTokens: secure }) as string);
  // only the manual has drawings: anything else is one piece of text
  const parts = $derived(source.includes('](fig:') ? sections(source) : null);
</script>

<div class="md">
  {#if parts}
    {#each parts as p, i (i)}
      {@const Figure = p.figure && FIGURES[p.figure.name]}
      <section class:with-figure={Figure}>
        {@html toHtml(p.heading)}
        {#if Figure}<div class="figure"><Figure alt={p.figure!.alt} /></div>{/if}
        <div class="text">{@html toHtml(p.body)}</div>
      </section>
    {/each}
  {:else}{@html toHtml(source)}{/if}
</div>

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
  .figure { margin: 12px 0 16px; }
</style>
