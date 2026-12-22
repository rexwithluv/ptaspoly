<script lang="ts">
  import { toasts } from '$lib/toast.svelte';
</script>

<div class="toasts" aria-live="polite">
  {#each toasts as toast (toast.id)}
    {#if toast.href}
      <a class="toast link {toast.kind}" href={toast.href}>{toast.text} →</a>
    {:else}
      <div class="toast {toast.kind}" role={toast.kind === 'error' ? 'alert' : 'status'}>{toast.text}</div>
    {/if}
  {/each}
</div>

<style>
  .toasts {
    position: fixed; z-index: 80; left: 50%; transform: translateX(-50%); bottom: calc(16px + var(--toast-lift, 0px) + env(safe-area-inset-bottom));
    /* --toast-lift: a screen with bars fixed at the bottom (a game on a phone) sets it so notices never cover them */
    display: grid; gap: 8px; width: min(440px, calc(100% - 32px)); pointer-events: none;
  }
  .toast {
    background: var(--text); color: var(--bg); padding: 12px 16px; border-radius: var(--radius); box-shadow: var(--shadow);
    font-weight: 700; animation: in 0.25s cubic-bezier(0.2, 0.8, 0.2, 1);
  }
  .toast.link { display: block; pointer-events: auto; text-decoration: none; }
  .toast.error { background: var(--bad); color: var(--bad-ink); }
  .toast.good { background: var(--good); color: var(--good-ink); }
  @keyframes in { from { transform: translateY(20px); opacity: 0; } }
</style>
