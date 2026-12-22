<script lang="ts" module>
  export type MoreItem =
    | { kind: 'check'; label: string; icon: string; checked: boolean; onselect: () => void }
    | { kind: 'link'; label: string; icon: string; href: string };
</script>

<script lang="ts">
  import { tick } from 'svelte';
  import Icon from '$lib/icons/Icon.svelte';

  /**
   * A «…» button that opens a small menu (WAI-ARIA menu button pattern): the game's tools in the
   * header of a narrow phone, where three icons do not fit next to the turn and the account.
   */
  let { label, items, id = 'more-menu' }: { label: string; items: MoreItem[]; id?: string } = $props();
  let open = $state(false);
  let button: HTMLButtonElement;
  let menu = $state<HTMLDivElement | null>(null);

  const entries = () => [...(menu?.querySelectorAll<HTMLElement>('[role^="menuitem"]') ?? [])];

  async function show(focusLast = false) {
    open = true;
    await tick();
    const all = entries();
    (focusLast ? all[all.length - 1] : all[0])?.focus();
  }
  function hide(refocus = true) {
    open = false;
    if (refocus) button?.focus();
  }

  function buttonKeys(e: KeyboardEvent) {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      show(e.key === 'ArrowUp');
    }
  }

  function menuKeys(e: KeyboardEvent) {
    const all = entries();
    const i = all.indexOf(document.activeElement as HTMLElement);
    let next: number | null = null;
    if (e.key === 'ArrowDown') next = i + 1;
    else if (e.key === 'ArrowUp') next = i - 1;
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = all.length - 1;
    else if (e.key === 'Escape') {
      e.preventDefault();
      e.stopPropagation();
      hide();
      return;
    } else if (e.key === 'Tab') {
      hide(false);
      return;
    }
    if (next === null) return;
    e.preventDefault();
    all[(next + all.length) % all.length]?.focus();
  }

  function choose(item: MoreItem) {
    if (item.kind === 'check') item.onselect();
    hide();
  }

  // a tap or click anywhere else closes it
  $effect(() => {
    if (!open) return;
    const away = (e: PointerEvent) => {
      const target = e.target as Node;
      if (!menu?.contains(target) && !button?.contains(target)) hide(false);
    };
    document.addEventListener('pointerdown', away, true);
    return () => document.removeEventListener('pointerdown', away, true);
  });
</script>

<span class="more">
  <button
    bind:this={button}
    type="button"
    class="plain more-btn"
    aria-haspopup="menu"
    aria-expanded={open}
    aria-controls={id}
    aria-label={label}
    title={label}
    onclick={() => (open ? hide() : show())}
    onkeydown={buttonKeys}
  ><Icon name="more" /></button>
  {#if open}
    <div bind:this={menu} {id} class="menu card" role="menu" aria-label={label} tabindex="-1" onkeydown={menuKeys}>
      {#each items as item (item.label)}
        {#if item.kind === 'check'}
          <button type="button" class="plain item" role="menuitemcheckbox" aria-checked={item.checked} tabindex="-1" onclick={() => choose(item)}>
            <Icon name={item.icon} /><span class="text">{item.label}</span>
            <span class="mark" aria-hidden="true">{#if item.checked}<Icon name="check" />{/if}</span>
          </button>
        {:else}
          <a class="item" role="menuitem" href={item.href} tabindex="-1" onclick={() => hide(false)}>
            <Icon name={item.icon} /><span class="text">{item.label}</span><span class="mark" aria-hidden="true"></span>
          </a>
        {/if}
      {/each}
    </div>
  {/if}
</span>

<style>
  .more { position: relative; display: inline-flex; }
  .more-btn {
    width: 36px; height: 36px; display: inline-grid; place-items: center; border-radius: 10px;
    color: var(--muted); background: var(--surface); border: 1px solid var(--line);
  }
  .more-btn[aria-expanded='true'] { color: var(--accent-ink); background: var(--accent); }
  /* themes give buttons borders, padding and shadows with a strong selector: keep it a small square */
  :global(:root[data-skin]) .more.more button.more-btn.more-btn {
    width: 34px; height: 34px; min-height: 0; min-width: 0; padding: 0; box-shadow: none;
  }
  .menu {
    position: absolute; z-index: 60; top: calc(100% + 6px); right: 0; min-width: 220px; max-width: calc(100vw - 16px);
    display: grid; gap: 2px; padding: 6px; background: var(--surface-2); box-shadow: var(--shadow);
  }
  .menu:focus { outline: none; }
  .item {
    display: grid; grid-template-columns: 22px 1fr 22px; align-items: center; gap: 10px; min-height: 44px;
    padding: 6px 10px; border-radius: 10px; color: var(--text); text-decoration: none; text-align: left;
    font-weight: 700; font-size: 0.95rem; background: transparent; border: 0; width: 100%;
  }
  :global(:root[data-skin]) .menu.menu button.item.item {
    min-height: 44px; padding: 6px 10px; border: 0; box-shadow: none; background: transparent; border-radius: 10px;
    color: var(--text); font-size: 0.95rem; justify-content: stretch;
  }
  .item:hover, .item:focus-visible { background: var(--surface); }
  :global(:root[data-skin]) .menu.menu button.item.item:hover,
  :global(:root[data-skin]) .menu.menu button.item.item:focus-visible { background: var(--surface); }
  .item:focus-visible { outline: 3px solid var(--focus, var(--accent)); outline-offset: -3px; }
  .mark { color: var(--accent); display: inline-grid; place-items: center; }
</style>
