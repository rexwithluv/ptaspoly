<script lang="ts">
  /* Your token and its colour, in the profile (#111): the colours of the list, which are told apart
     also with colour blindness, or any other with the browser's own picker. */
  import { PALETTE_SHOWN, PLAYER_PALETTE } from '$lib/colors';
  import { t } from '$lib/i18n/index.svelte';
  import Piece, { PIECES } from './Piece.svelte';

  let { piece = $bindable(), color = $bindable() }: { piece: string; color: string } = $props();
  const own = $derived(!(PLAYER_PALETTE as readonly string[]).includes(color));
</script>

<div class="pieces" role="radiogroup" aria-label={t('auth.piece')}>
  {#each PIECES as p (p)}
    <button type="button" role="radio" aria-checked={piece === p} class="piecebtn plain" class:on={piece === p} onclick={() => (piece = p)}>
      <Piece piece={p} {color} size={36} ring />
      <span class="small">{t(`piece.${p}`)}</span>
    </button>
  {/each}
</div>
<fieldset class="colors">
  <legend>{t('profile.color')}</legend>
  <div class="swatches">
    {#each PALETTE_SHOWN as { color: c, name } (c)}
      <label class="swatch" style="--c: {c}" title={t(name)}>
        <input type="radio" name="color" value={c} bind:group={color} aria-label={t(name)} />
      </label>
    {/each}
  </div>
  <label class="own choice" class:on={own}>
    <input type="color" bind:value={color} />
    <span><span class="own-name">{t('profile.color_any')}</span><span class="small muted">{t('profile.color_any_help')}</span></span>
  </label>
  <p class="small muted">{t('profile.color_help')}</p>
</fieldset>

<style>
  .pieces { display: grid; grid-template-columns: repeat(auto-fill, minmax(66px, 1fr)); gap: 6px 4px; }
  @media (min-width: 900px) { .pieces { grid-template-columns: repeat(auto-fill, minmax(88px, 1fr)); } }
  .piecebtn { display: grid; justify-items: center; gap: 4px; padding: 8px 2px; border-radius: var(--radius); border: 2px solid transparent; color: var(--text); background: transparent; min-width: 0; }
  .piecebtn .small { font-size: 0.78rem; }
  /* «Botafumeiro» in one line, even at 320 px */
  @media (max-width: 379px) { .piecebtn { padding-inline: 0; } .piecebtn .small { font-size: 0.74rem; } }
  .piecebtn.on { border-color: var(--accent); background: var(--surface-2); font-weight: 800; }
  .colors { border: 0; padding: 0; margin-inline: 0; margin-bottom: 0; display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; min-width: 0; }
  .colors legend { font-weight: 700; padding: 0; margin-bottom: 8px; }
  .colors p { margin: 0; }
  .swatches { --s: 44px; display: grid; grid-template-columns: repeat(7, var(--s)); justify-content: space-between; gap: 8px 2px; max-width: 380px; }
  .swatch { position: relative; width: var(--s); height: var(--s); border-radius: 50%; background: var(--c); border: 5px solid transparent; box-shadow: inset 0 0 0 1.5px var(--text); cursor: pointer; background-clip: padding-box; }
  .swatch input { position: absolute; inset: -5px; width: var(--s); height: var(--s); opacity: 0; margin: 0; cursor: pointer; }
  .swatch:has(input:checked) { box-shadow: inset 0 0 0 1.5px var(--text), 0 0 0 3px var(--accent); }
  .swatch:has(input:focus-visible) { outline: 3px solid var(--focus); outline-offset: 4px; }
  /* seven across even at 320 px */
  @media (max-width: 379px) { .swatches { --s: 38px; } }
  .own { display: flex; align-items: center; gap: 12px; padding: 10px 12px; min-height: 56px; cursor: pointer; justify-self: start; width: min(100%, 380px); }
  .own > span { display: grid; gap: 1px; }
  .own-name { font-weight: 700; }
  /* the browser's own colour input, drawn as one more round swatch */
  .own input {
    appearance: none; -webkit-appearance: none; box-sizing: border-box; flex: none; width: 34px; height: 34px; min-height: 0; margin: 0; padding: 0;
    border: 1.5px solid var(--text); border-radius: 50%; background: none; overflow: hidden; cursor: pointer;
  }
  .own input::-webkit-color-swatch-wrapper { padding: 0; }
  .own input::-webkit-color-swatch { border: 0; border-radius: 50%; }
  .own input::-moz-color-swatch { border: 0; border-radius: 50%; }
  .own:has(input:focus-visible) { outline: 3px solid var(--focus); outline-offset: 3px; }
</style>
