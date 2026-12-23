<script lang="ts">
  /*
   * The card every drawing of the manual sits on. Made with the app's own pieces and the theme's
   * colours, so it always looks like the game. For a screen reader it is one picture with its
   * description (the one written in the manual): what is inside is hidden from it.
   */
  import type { Snippet } from 'svelte';
  let { title, alt, children }: { title: string; alt: string; children: Snippet } = $props();
</script>

<div class="fig" role="img" aria-label={alt}>
  <div class="in" aria-hidden="true">
    <p class="title">{title}</p>
    {@render children()}
  </div>
</div>

<style>
  .fig { width: 100%; max-width: 440px; border: 2px solid var(--card-edge); border-radius: var(--radius); background: var(--surface-2); color: var(--text); overflow: hidden; container-type: inline-size; }
  .in { padding: 14px; display: grid; gap: 12px; line-height: 1.25; overflow-wrap: normal; }
  .in :global(p) { margin: 0; max-width: none; }
  .title { font-family: var(--f-display); font-weight: var(--display-weight); text-transform: var(--display-case); font-size: 1.2rem; line-height: 1.2; }
  /* the parts the drawings share */
  .in :global(small) { color: var(--muted); font-size: 0.9rem; }
  .in :global(.head) { font-weight: 700; line-height: 1.2; }
  .in :global(.sum) { font-family: var(--f-num); font-weight: 700; font-size: 1.1rem; white-space: nowrap; }
  .in :global(.pn) { background: var(--surface); border: 1.5px solid var(--control); border-radius: var(--radius-sm); padding: 10px; display: grid; gap: 8px; align-content: start; min-width: 0; }
  .in :global(.pn.mid) { justify-items: center; text-align: center; }
  .in :global(.pn.yes) { border: 2.5px solid var(--good); }
  .in :global(.pn.no) { border: 2.5px solid var(--bad); }
  .in :global(.two) { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  .in :global(.three) { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
  .in :global(.line) { display: flex; align-items: center; gap: 8px; }
  .in :global(.line.mid) { justify-content: center; }
  .in :global(.line.apart) { justify-content: space-between; }
  .in :global(.good) { color: var(--good); font-weight: 800; }
  .in :global(.bad) { color: var(--bad); font-weight: 700; }
  .in :global(.dim) { color: var(--muted); }
  .in :global(.nr) {
    display: inline-grid; place-items: center; flex: none; width: 24px; height: 24px; border-radius: 50%;
    background: var(--accent); color: var(--accent-ink); font-family: var(--f-num); font-weight: 700; font-size: 0.9rem;
  }
  .in :global(.key) {
    display: inline-flex; align-items: center; justify-content: center; padding: 6px 10px; border-radius: var(--radius-btn);
    border: max(var(--btn-bw), 1.5px) solid var(--btn-edge-2); background: var(--surface-2); text-align: center; line-height: 1.15;
    font-family: var(--btn-font); font-weight: var(--btn-weight); text-transform: var(--btn-case); letter-spacing: var(--btn-track); font-size: 0.85rem;
  }
  .in :global(.line > *), .in :global(.pn > *) { min-width: 0; }
  .in :global(.line > svg), .in :global(.nr) { flex: none; }
  /* the narrowest phones: the same drawing, tighter */
  @container (max-width: 300px) {
    .in { padding: 10px; gap: 8px; font-size: 0.9rem; }
    .in :global(small) { font-size: 0.82rem; }
    .in :global(.pn) { padding: 8px 6px; }
    .in :global(:is(.two, .three)) { gap: 6px; }
    .in :global(.key) { padding: 5px 4px; font-size: 0.75rem; }
    .in :global(.sum) { font-size: 1rem; }
    .in :global(.pn > .line.head) { gap: 5px; font-size: 0.85rem; }
    .in :global(.nr) { width: 20px; height: 20px; font-size: 0.8rem; }
  }
  .in :global(.key.main) { background: var(--accent); color: var(--accent-ink); }
</style>
