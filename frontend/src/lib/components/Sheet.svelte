<script lang="ts">
  import { onMount, type Snippet } from 'svelte';
  let { onclose, label, children, wide = false, role = 'dialog' }: {
    onclose: () => void; label: string; children: Snippet; wide?: boolean; role?: 'dialog' | 'alertdialog';
  } = $props();
  let el: HTMLDivElement;

  // a[href], not [href]: the icons' <use href> would match and cannot take the focus
  const FOCUSABLE = 'button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

  // move focus inside, keep it there (Tab wraps) and give it back when the dialog closes
  onMount(() => {
    const previous = document.activeElement as HTMLElement | null;
    const first = el.querySelector<HTMLElement>('[autofocus]') ?? el.querySelector<HTMLElement>(FOCUSABLE) ?? el;
    first.focus();
    return () => previous?.focus?.();
  });

  function key(e: KeyboardEvent) {
    if (e.key === 'Escape') {
      e.stopPropagation();
      onclose();
      return;
    }
    if (e.key !== 'Tab') return;
    const items = [...el.querySelectorAll<HTMLElement>(FOCUSABLE)];
    if (!items.length) return;
    const [first, last] = [items[0], items[items.length - 1]];
    if (e.shiftKey && document.activeElement === first) {
      last.focus();
      e.preventDefault();
    } else if (!e.shiftKey && document.activeElement === last) {
      first.focus();
      e.preventDefault();
    }
  }
</script>

<div class="backdrop" onclick={onclose} role="presentation"></div>
<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<div bind:this={el} class="sheet card dialog" class:wide {role} aria-modal="true" aria-label={label} tabindex="-1" onkeydown={key}>
  {@render children()}
</div>

<style>
  .backdrop { position: fixed; inset: 0; background: var(--scrim); z-index: 40; animation: fade 0.2s; }
  .sheet {
    position: fixed; z-index: 41; left: 50%; bottom: 0; transform: translateX(-50%); width: min(520px, 100%);
    border-radius: 22px 22px 0 0; max-height: 88dvh; overflow: auto; display: grid; gap: 12px;
    padding-bottom: calc(16px + env(safe-area-inset-bottom)); animation: up 0.28s cubic-bezier(0.2, 0.8, 0.2, 1);
    background: var(--surface-2);
  }
  .sheet:focus { outline: none; }
  .sheet.wide { width: min(720px, 100%); }
  @media (min-width: 900px) {
    .sheet { bottom: auto; top: 50%; transform: translate(-50%, -50%); border-radius: 22px; animation: pop 0.22s ease; }
  }
  @keyframes up { from { transform: translate(-50%, 40%); opacity: 0; } }
  @keyframes pop { from { transform: translate(-50%, -46%); opacity: 0; } }
  @keyframes fade { from { opacity: 0; } }
</style>
