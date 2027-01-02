<script lang="ts">
  /*
   * An achievement's medal (v3): yours has a solid rim, one waiting for you is gold with a dot, and
   * the ones still to get are dashed. Only a picture: its name and how it stands are always said beside it.
   */
  import { iconAt, MEDAL_ICONS } from '$lib/icons/medals';

  let { name, level = 1, state = 'done', size = 66, dot = false }: { /** null: a secret one */ name: string | null; /** some change their drawing as you go up */ level?: number; state?: 'done' | 'gold' | 'off'; size?: number; dot?: boolean } = $props();
  const icon = $derived(name ? iconAt(name, level) : undefined);
</script>

<span class="medal {state}" style="--s: {size}px" aria-hidden="true">
  {#if !icon}<span class="q">?</span>
  {:else if MEDAL_ICONS[icon]}
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" focusable="false">{@html MEDAL_ICONS[icon]}</svg>
  {:else}<svg viewBox="0 0 24 24" focusable="false"><use href="#i-{icon}" /></svg>{/if}
  {#if dot}<i class="dot"></i>{/if}
</span>

<style>
  .medal { position: relative; flex: none; display: grid; place-items: center; width: var(--s); height: var(--s); border-radius: 50%; border: 2px solid var(--text);
    --back: var(--surface-2); --rim: var(--accent); background: var(--back); box-shadow: inset 0 0 0 3px var(--back), inset 0 0 0 4.5px var(--rim); color: var(--text); line-height: 0; }
  svg { width: 58%; height: 58%; stroke-width: var(--icon-sw); }
  /* gold is gold on every theme, light or dark: its drawing keeps the ink that is read on it */
  .gold { --back: #efd9a0; --rim: #8a6414; color: #1f1a14; border-color: #1f1a14; --icon-2: #8c1c2c; --icon-fill: #fff3d0; }
  .gold svg { --surface: #fffaf0; }
  .off { border-style: dashed; border-color: var(--control); box-shadow: none; background: none; color: var(--muted); }
  .off svg { opacity: 0.75; }
  .q { font-family: var(--f-display); font-size: calc(var(--s) * 0.42); line-height: 1; }
  .dot { position: absolute; right: -2px; top: -2px; width: 17px; height: 17px; border-radius: 50%; background: var(--accent); border: 2.5px solid var(--surface); }
</style>
