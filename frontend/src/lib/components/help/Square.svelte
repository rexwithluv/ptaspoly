<script lang="ts">
  /* A square of the board, small: a street with its colour (and its casiñas and owner) or one with an icon. */
  import type { Snippet } from 'svelte';
  import Icon from '../Icon.svelte';
  let { name = '', icon, houses = 0, owner, children }: {
    name?: string; icon?: string; houses?: number; owner?: string; children?: Snippet;
  } = $props();
</script>

<span class="sq paper">
  {#if icon}<span class="only"><Icon name={icon} size="26px" /></span>
  {:else}
    <span class="band">{#each { length: houses }, i (i)}<Icon name="house" size="11px" />{/each}</span>
    <span class="name">{name}</span>
  {/if}
  {#if owner}<span class="owner" style="background:{owner}"></span>{/if}
  {#if children}<span class="on">{@render children()}</span>{/if}
</span>

<style>
  .sq {
    position: relative; flex: none; width: 58px; height: 62px; display: flex; flex-direction: column;
    background: var(--sq-bg); color: var(--text); border: 1.5px solid var(--board-frame); margin-right: -1.5px;
  }
  .band { height: 14px; flex: none; display: flex; align-items: center; justify-content: center; background: var(--g2); color: var(--sq-bg); border-bottom: 1.5px solid var(--board-frame); }
  .name { padding: 4px 1px 0; text-align: center; font-family: var(--f-board); font-weight: var(--board-weight); text-transform: var(--board-case); font-size: 0.62rem; line-height: 1.1; }
  .only { flex: 1; display: grid; place-items: center; color: var(--icon); }
  .owner { position: absolute; right: 3px; bottom: 3px; width: 12px; height: 12px; border-radius: 50%; border: 1.5px solid var(--text); }
  .on { position: absolute; left: 50%; bottom: 2px; transform: translateX(-50%); display: flex; }
</style>
