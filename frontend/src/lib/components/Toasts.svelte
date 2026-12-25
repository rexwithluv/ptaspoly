<script lang="ts">
  import { page } from '$app/state';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { dismiss, pathOf, toasts, type Toast } from '$lib/toast.svelte';

  // a notice about the page you just opened has nothing left to say
  $effect(() => {
    const here = pathOf(page.url.pathname);
    for (const n of [...toasts]) if (n.href && pathOf(n.href) === here) dismiss(n.id);
  });

  /** swipe sideways to take a notice away (an X does the same) */
  let drag = $state<{ id: number; x0: number; y0: number; dx: number; moved: boolean } | null>(null);
  function down(e: PointerEvent, n: Toast) {
    if (e.button !== 0 || (e.target as HTMLElement).closest('.close')) return;
    drag = { id: n.id, x0: e.clientX, y0: e.clientY, dx: 0, moved: false };
  }
  function move(e: PointerEvent) {
    if (!drag) return;
    const dx = e.clientX - drag.x0, dy = e.clientY - drag.y0;
    if (!drag.moved && Math.abs(dx) < 8) return;
    if (!drag.moved && Math.abs(dy) > Math.abs(dx)) { drag = null; return; }
    if (!drag.moved) (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
    drag.moved = true;
    drag.dx = dx;
  }
  function up(e: PointerEvent) {
    if (!drag) return;
    const d = drag;
    if (d.moved && Math.abs(d.dx) > 80) dismiss(d.id);
    if (d.moved) {
      // a swipe is not a tap: the link under the finger stays put
      const stop = (ev: Event) => { ev.preventDefault(); ev.stopPropagation(); };
      (e.currentTarget as HTMLElement).addEventListener('click', stop, { capture: true, once: true });
      setTimeout(() => (e.currentTarget as HTMLElement | null)?.removeEventListener('click', stop, { capture: true }), 0);
    }
    drag = null;
  }
  const offset = (id: number) => (drag?.id === id && drag.moved ? drag.dx : 0);
</script>

<div class="toasts" aria-live="polite">
  {#each toasts as n (n.id)}
    {#if n.label && n.href}
      {@const dx = offset(n.id)}
      <div class="toast lead" class:dragging={dx !== 0} style="--ms:{n.ms}ms; transform: translateX({dx}px); opacity: {1 - Math.min(Math.abs(dx) / 240, 0.7)}"
        onpointerdown={(e) => down(e, n)} onpointermove={move} onpointerup={up} onpointercancel={() => (drag = null)} role="group" aria-label={n.label}>
        <a href={n.href} onclick={() => dismiss(n.id)}>
          <span class="disc"><Icon name={n.icon ?? 'dice'} size="1.45em" /></span>
          <span class="words"><span class="label">{n.label}</span><b>{n.text}</b></span>
          <span class="go">{n.action ?? t('notice.go')}<Icon name="next" size="1em" /></span>
        </a>
        <button type="button" class="plain close" onclick={() => dismiss(n.id)} aria-label={t('notice.close')}><Icon name="close" size="1.15em" /></button>
        <span class="bar" aria-hidden="true"></span>
      </div>
    {:else if n.href}
      <a class="toast link {n.kind}" href={n.href} onclick={() => dismiss(n.id)}>{n.text} <Icon name="next" size="1em" /></a>
    {:else}
      <div class="toast {n.kind}" role={n.kind === 'error' ? 'alert' : 'status'}>{n.text}</div>
    {/if}
  {/each}
</div>

<style>
  .toasts {
    position: fixed; z-index: 80; left: 50%; transform: translateX(-50%); bottom: calc(16px + var(--toast-lift, 0px) + env(safe-area-inset-bottom));
    /* --toast-lift: a screen with bars fixed at the bottom (a game on a phone) sets it so notices never cover them */
    display: grid; gap: 8px; width: min(440px, calc(100% - 24px)); pointer-events: none;
  }
  /* a question rising from the bottom has to be read: the notices wait at the top */
  @media (max-width: 899px) {
    :global(body:has(.sheet[aria-modal='true'])) .toasts { top: calc(12px + env(safe-area-inset-top)); bottom: auto; }
  }
  .toast {
    background: var(--text); color: var(--bg); padding: 12px 16px; border-radius: var(--radius); box-shadow: var(--shadow);
    font-weight: 700; animation: in 0.25s cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .toast.link { display: flex; align-items: center; gap: 6px; pointer-events: auto; text-decoration: none; }
  .toast.error { background: var(--bad); color: var(--bad-ink); }
  .toast.good { background: var(--good); color: var(--good-ink); }

  /* a notice that leads somewhere: the theme's accent, so it never blends into the page */
  .lead {
    position: relative; overflow: hidden; display: flex; align-items: center; gap: 4px; padding: 0;
    background: var(--accent); color: var(--accent-ink);
    border: 2px solid color-mix(in srgb, var(--accent-ink) 25%, transparent);
    box-shadow: 0 14px 34px rgb(0 0 0 / 0.45); pointer-events: auto; touch-action: pan-y; user-select: none;
    transition: transform 0.2s, opacity 0.2s;
  }
  .lead.dragging { transition: none; }
  .lead a { flex: 1; min-width: 0; display: flex; align-items: center; gap: 12px; padding: 12px 4px 14px 12px; color: inherit; text-decoration: none; }
  .disc { display: grid; place-items: center; width: 42px; height: 42px; border-radius: 50%; background: var(--accent-ink); color: var(--accent); flex-shrink: 0; }
  .words { display: grid; gap: 1px; flex: 1; min-width: 0; }
  .label { font-family: var(--f-label); text-transform: var(--label-case); letter-spacing: var(--label-track); font-size: 0.74rem; font-weight: 700; opacity: 0.9; }
  .words b { font-size: 1.08rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .go {
    display: inline-flex; align-items: center; gap: 4px; padding: 9px 12px; border-radius: var(--radius-sm, 6px);
    background: var(--accent-ink); color: var(--accent); flex-shrink: 0;
    font-family: var(--f-label); text-transform: var(--label-case); letter-spacing: var(--label-track); font-weight: 800; font-size: 0.85rem;
  }
  .close {
    display: grid; place-items: center; width: 44px; height: 44px; margin-right: 4px; padding: 0; flex-shrink: 0;
    background: none; border: 0; color: inherit; cursor: pointer; border-radius: var(--radius-sm, 6px);
  }
  .close:hover { background: color-mix(in srgb, var(--accent-ink) 12%, transparent); }
  .bar {
    position: absolute; left: 0; bottom: 0; height: 4px; width: 100%; background: var(--accent-ink); opacity: 0.45;
    transform-origin: left; animation: time var(--ms) linear forwards;
  }
  @keyframes time { to { transform: scaleX(0); } }
  @keyframes in { from { transform: translateY(20px); opacity: 0; } }
  @media (prefers-reduced-motion: reduce) { .toast { animation: none; } .bar { animation: none; display: none; } }
</style>
