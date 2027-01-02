<script>
  import PieceFrame from '$lib/components/PieceFrame.svelte';
  import ProfileCover from '$lib/components/ProfileCover.svelte';
  import Mark from './Mark.svelte';
  let { v, on, name, title, gl } = $props();
</script>
<div class="card head">
  <div class="top"><ProfileCover cover="vila" color="#366c29" />
    {#if on && (v === 'c' || v === 'd')}<span class="ribbon" class:red={v === 'd'}><Mark /> {name}</span>{/if}</div>
  <div class="body">
    <div class="token"><PieceFrame frame={null} piece="octopus" color="#366c29" size={104} />
      {#if on && v === 'b'}<span class="seal"><Mark size="26px" /></span>{/if}</div>
    <div class="line"><h2 class="name">Uxía</h2>{#if on && v === 'a'}<span class="pill"><Mark /> {name}</span>{/if}</div>
    {#if on && v === 'b'}<p class="under">{name}</p>{/if}
    {#if title}<p class="title">{title}</p>{/if}
    <p class="muted">@uxia · {gl ? 'ela' : 'ella'} · {gl ? 'desde novembro de 2026' : 'desde noviembre de 2026'}</p>
    <p class="motto">«{gl ? 'Unha partida máis e déitome' : 'Una partida más y me acuesto'}»</p>
  </div>
</div>
<style>
  .head { padding: 0; overflow: hidden; }
  .top { position: relative; }
  .body { padding: 0 18px 18px; }
  .token { position: relative; width: fit-content; margin-top: -66px; padding: 5px; border-radius: 50%; background: var(--surface); box-shadow: 0 0 0 2px var(--text); line-height: 0; }
  .line { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; margin-top: 6px; }
  .name { margin: 0; font-family: var(--f-display); font-weight: var(--display-weight); font-size: 2rem; line-height: 1.15; }
  p { margin: 2px 0 0; }
  .motto { font-style: italic; margin-top: 8px; font-size: 1.08rem; }
  .pill, .ribbon { display: inline-flex; align-items: center; gap: 6px; padding: 3px 11px 3px 8px; border: 2px solid var(--text); background: var(--surface-2); color: var(--text); font-weight: 700; }
  .pill { border-radius: 99px; }
  .ribbon { position: absolute; left: 0; top: 14px; border-left: 0; border-radius: 0 99px 99px 0; }
  .title { color: var(--accent); font-style: italic; font-weight: 700; font-size: 1.1rem; }
  .red { background: var(--accent); color: var(--accent-ink); --icon-fill: transparent; --icon-2: currentColor; }
  .seal { position: absolute; right: -8px; bottom: -2px; display: grid; place-items: center; width: 42px; height: 42px; border-radius: 50%; border: 2px solid var(--text); background: var(--surface-2); color: var(--text); }
  .under { color: var(--accent); font-weight: 700; }
</style>
