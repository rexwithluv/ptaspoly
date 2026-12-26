<script lang="ts">
  /**
   * Long pages to read (the manual, What's new, the legal texts). On a wide screen an index of
   * the page's h2 headings stays on the left and marks where you are; the text keeps a comfortable
   * line length, and with `figures` the manual's drawings sit beside the text instead of under it.
   * On a phone nothing changes: the index is not shown and the page reads as before.
   */
  import { untrack, type Snippet } from 'svelte';
  import BackLink from './BackLink.svelte';
  import { t } from '$lib/i18n/index.svelte';

  let { children, figures = false, width = 760 }: { children: Snippet; figures?: boolean; width?: number } = $props();

  type Item = { id: string; text: string };
  let main: HTMLElement;
  let items = $state<Item[]>([]);
  let current = $state<string | null>(null);

  const slug = (s: string) =>
    's-' + s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

  /** the headings on the page now: each gets an id to link to (the markdown has none) */
  function scan() {
    const seen = new Set<string>();
    const found: Item[] = [];
    for (const h of main.querySelectorAll<HTMLElement>('h2')) {
      const text = (h.dataset.toc ?? h.textContent ?? '').trim();
      if (!text) continue;
      let id = h.id || slug(text);
      for (let n = 2; seen.has(id); n++) id = `${slug(text)}-${n}`;
      h.id = id;
      seen.add(id);
      found.push({ id, text });
    }
    if (found.map((i) => i.id + i.text).join('|') !== items.map((i) => i.id + i.text).join('|')) items = found;
    mark();
  }

  /** the section being read: the last heading above the top of the window (hidden ones do not count) */
  function mark() {
    const top = (parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--top-chrome')) || 64) + 24;
    let at: string | null = items[0]?.id ?? null;
    for (const { id } of items) {
      const h = document.getElementById(id);
      if (!h || h.offsetParent === null) continue;
      if (h.getBoundingClientRect().top <= top) at = id;
    }
    current = at;
  }

  $effect(() => untrack(() => {
    scan();
    const watch = new MutationObserver(scan);
    watch.observe(main, { childList: true, subtree: true });
    let frame = 0;
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(() => { frame = 0; mark(); });
    };
    addEventListener('scroll', onScroll, { passive: true });
    return () => {
      watch.disconnect();
      removeEventListener('scroll', onScroll);
      if (frame) cancelAnimationFrame(frame);
    };
  }));

  function go(e: MouseEvent, id: string) {
    const h = document.getElementById(id);
    if (!h) return;
    e.preventDefault();
    // a version folded away in What's new: open it first
    for (let d = h.closest('details'); d; d = d.parentElement?.closest('details') ?? null) d.open = true;
    const calm = document.documentElement.dataset.motion === 'reduced' || matchMedia('(prefers-reduced-motion: reduce)').matches;
    h.setAttribute('tabindex', '-1');
    h.scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: 'start' });
    h.focus({ preventScroll: true });
    history.replaceState(history.state, '', `#${id}`);
    current = id;
  }
</script>

<div class="reading" class:has-toc={items.length > 1} class:figures style="--main: {width}px">
  {#if items.length > 1}
    <nav class="toc" aria-label={t('toc.title')}>
      <p class="toc-title">{t('toc.title')}</p>
      <ol>
        {#each items as item (item.id)}
          <li><a href="#{item.id}" aria-current={current === item.id ? 'location' : undefined} onclick={(e) => go(e, item.id)}>{item.text}</a></li>
        {/each}
      </ol>
    </nav>
  {/if}
  <div class="main" bind:this={main}><div class="up"><BackLink /></div>{@render children()}</div>
</div>

<style>
  .reading { max-width: calc(var(--main) + 32px); margin: 0 auto; padding: 0 max(16px, env(safe-area-inset-left)); }
  .toc { display: none; }
  .main { min-width: 0; }
  .up { margin: 16px 0 -12px; }
  .main :global(h2) { scroll-margin-top: calc(var(--top-chrome, 64px) + 12px); }
  /* a comfortable line to read, also when the column is wide */
  .main :global(.md p), .main :global(.md li) { max-width: 70ch; }
  @media (min-width: 1000px) {
    /* the index's place is kept while the text is loading: it used to push the whole page aside */
    .reading.has-toc, .reading:has(:global(.loading)) { max-width: calc(var(--main) + 280px); display: grid; grid-template-columns: 220px minmax(0, 1fr); gap: 24px; align-items: start; }
    .reading:not(.has-toc):has(:global(.loading)) .main { grid-column: 2; }
    .toc {
      display: block; position: sticky; top: calc(var(--top-chrome, 64px) + 16px); margin-top: 16px;
      max-height: calc(100vh - var(--top-chrome, 64px) - 32px); overflow: auto;
      background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius); padding: 10px 8px;
    }
    .toc-title { margin: 0 8px 6px; font-weight: 800; font-size: 0.85rem; color: var(--muted); }
    .toc ol { list-style: none; margin: 0; padding: 0; display: grid; gap: 2px; }
    .toc a {
      display: block; padding: 7px 10px; border-radius: var(--radius-sm, 4px); color: var(--text); text-decoration: none;
      line-height: 1.3; font-size: 0.95rem;
    }
    .toc a:hover { background: var(--surface-2); text-decoration: underline; }
    .toc a[aria-current] { background: var(--surface-2); box-shadow: inset 4px 0 0 var(--accent); font-weight: 800; }
    /* the manual's drawings beside the text they explain, in their own column */
    .figures .main :global(.with-figure) { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 380px); gap: 0 30px; align-items: start; }
    .figures .main :global(.with-figure > h2) { grid-column: 1 / -1; }
    .figures .main :global(.with-figure > .text) { grid-area: 2 / 1; }
    .figures .main :global(.with-figure > .figure) { grid-area: 2 / 2; margin: 4px 0 8px; }
    .figures .main :global(.text > :first-child) { margin-top: 0; }
  }
</style>
