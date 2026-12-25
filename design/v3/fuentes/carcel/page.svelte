<script lang="ts">
  import { page } from '$app/state';
  import Icon from '$lib/icons/Icon.svelte';
  import Piece from '$lib/components/Piece.svelte';
  const v = $derived(page.url.searchParams.get('v') ?? 'n1');
  type J = { id: string; name: string; help: string; sq: string; go: string; ic: string; gic: string; hint: string; pay: string; card: string; ev: string; out: string };
  const J: J[] = [
    { id: 'cruising', name: 'Cruising', help: 'La de este tablero', sq: 'Cruising', go: '¡A Cruising!', ic: 'lamp', gic: 'taxi', hint: 'Estás de Cruising. Saca dobles, paga el taxi o usa una carta.', pay: 'Pagar el taxi', card: 'Tu prima tiene coche y te viene a buscar. Guarda esta carta para salir de Cruising.', ev: '¡Bea se fue de Cruising!', out: 'Bea pagó el taxi y volvió de Cruising.' },
    { id: 'abuela', name: 'Casa de la abuela', help: 'Hasta el postre no sales', sq: 'Abuela', go: '¡A comer!', ic: '_pot', gic: '_spoon', hint: 'Estás en casa de la abuela y aún falta el postre. Saca dobles, paga los pasteles o usa una carta.', pay: 'Pagar los pasteles', card: '«Abuela, que pierdo el bus». Y cuela. Guarda esta carta para salir de casa de la abuela.', ev: '¡Bea se fue a comer a casa de la abuela!', out: 'Bea pagó los pasteles y salió de casa de la abuela con tres táperes.' },
    { id: 'atasco', name: 'Atasco en la AP-9', help: 'Con peaje, claro', sq: 'Atasco', go: '¡Al atasco!', ic: '_jam', gic: '_cone', hint: 'Estás en el atasco de la AP-9. Saca dobles, paga el peaje o usa una carta.', pay: 'Pagar el peaje', card: 'Conoces un atajo por la nacional. Guarda esta carta para salir del atasco.', ev: '¡Bea se metió en el atasco de la AP-9!', out: 'Bea pagó el peaje y salió del atasco.' },
    { id: 'ventanilla', name: 'La ventanilla', help: 'Siempre falta un papel', sq: 'Ventanilla', go: '¡Falta un papel!', ic: '_desk', gic: '_stamp', hint: 'Estás en la ventanilla y te falta un papel. Saca dobles, paga la gestoría o usa una carta.', pay: 'Pagar la gestoría', card: 'Tu prima trabaja en el concello y te cuela. Guarda esta carta para salir de la ventanilla.', ev: '¡A Bea le falta un papel! A la ventanilla.', out: 'Bea pagó la gestoría y salió de la ventanilla con todo sellado.' },
    { id: 'carcel', name: 'La cárcel de siempre', help: 'La de toda la vida', sq: 'Cárcel', go: '¡A la cárcel!', ic: '_bars', gic: '_whistle', hint: 'Estás en la cárcel. Saca dobles, paga la fianza o usa una carta.', pay: 'Pagar la fianza', card: 'Encuentras una lima dentro de una empanada. Guarda esta carta para salir de la cárcel.', ev: '¡Bea se fue a la cárcel!', out: 'Bea pagó la fianza y salió de la cárcel.' }
  ];
  const A = J[1];
  const S: Record<string, string> = {
    _pot: '<path d="M5 10h14v7a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3z" style="fill:var(--icon-fill)"/><path d="M3.5 10h17M5 13H3M19 13h2"/><path d="M9 7c0-1.5 1.4-1.5 1.4-3M13.6 7c0-1.5 1.4-1.5 1.4-3" style="stroke:var(--icon-2)"/>',
    _spoon: '<path d="M7 3v5a2.5 2.5 0 0 0 5 0V3M9.500 3v18"/><path d="M17 3c-2 1.500-2.500 4-2.500 6.500 0 1.500 1 2.500 2.500 2.500z" style="fill:var(--icon-2)"/><path d="M17 12v9"/>',
    _jam: '<path d="M2.500 9.500 4 6h6l1.500 3.500V13h-9z" style="fill:var(--icon-fill)"/><path d="M12.500 17.500 14 14h6l1.500 3.500V21h-9z" style="fill:var(--icon-fill)"/><path d="M4.500 13v1.500M9.500 13v1.500M14.500 21v1M19.500 21v1M2.500 9.500h9M12.500 17.500h9"/><path d="M15 4.500h6M15 8.500h6" style="stroke:var(--icon-2)"/>',
    _cone: '<path d="M10.500 3h3L18 19H6z" style="fill:var(--icon-fill)"/><path d="M9.300 8h5.400M7.900 13.500h8.200" style="stroke:var(--icon-2)"/><path d="M3.500 20.500h17"/>',
    _desk: '<path d="M4 4h16v10H4z" style="fill:var(--icon-fill)"/><circle cx="12" cy="8" r="2"/><path d="M8.500 14a3.500 3.500 0 0 1 7 0"/><path d="M2.500 14h19v3h-19zM5 17v4M19 17v4"/><path d="M9.500 20h5" style="stroke:var(--icon-2)"/>',
    _stamp: '<path d="M9.500 3.500h5l-1 7h5V15h-13v-4.500h5z" style="fill:var(--icon-fill)"/><path d="M5.500 18h13M8 21h8" style="stroke:var(--icon-2)"/>',
    _bars: '<rect x="4" y="3.500" width="16" height="17" rx="1.500" style="fill:var(--icon-fill)"/><path d="M8 3.500v17M12 3.500v17M16 3.500v17"/><path d="M4 12h16" style="stroke:var(--icon-2)"/>',
    _whistle: '<path d="M3 9h12.500v2.500A5.500 5.500 0 1 1 6 14.500L3 13z" style="fill:var(--icon-fill)"/><circle cx="10.500" cy="14.500" r="1.800" style="fill:var(--icon-2)"/><path d="M17.500 5.500 19 4M19 8.500h2M14 5V3" style="stroke:var(--icon-2)"/>'
  };
</script>

{#snippet ico(n: string, size: string)}{#if n[0] === '_'}<svg viewBox="0 0 24 24" width={size} height={size} class="ic" fill="none" stroke="currentColor" style="stroke-width:var(--icon-sw);flex:none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{@html S[n]}</svg>{:else}<Icon name={n as any} {size} />{/if}{/snippet}
{#snippet squares(j: J)}<span class="sqs"><span class="sq">{@render ico(j.ic, '30px')}<b>{j.sq}</b></span><span class="sq">{@render ico(j.gic, '30px')}<b>{j.go}</b></span></span>{/snippet}

<div class="m stack" class:wide={v === 'all'}>
{#if v === 'n1' || v === 'n2'}
  {@const cur = v === 'n1' ? 0 : 1}
  <div class="card stack"><h2>Reglas de la casa</h2>
    <fieldset><legend><strong>La cárcel de esta partida</strong><span class="small muted bl">Solo cambian el nombre, los dibujos y los textos. Se entra y se sale igual en todas.</span></legend>
      <div class="opts">{#each J as j, i}<label class="choice" class:on={i === cur}><input type="radio" name="j" checked={i === cur} />{@render ico(j.ic, '28px')}<span><strong>{j.name}</strong><span class="small muted bl">{j.help}</span></span></label>{/each}</div></fieldset>
    <div class="pv"><span class="lbl">Así queda en el tablero</span>{@render squares(J[cur])}</div>
  </div>
{:else if v === 'game'}
  <div class="card stack act"><h2>Te toca</h2><p>{A.hint}</p>
    <button><Icon name="dice" />Tirar los dados</button><button class="secondary">{A.pay} · 50 ptas</button><button class="secondary">Usar la carta para salir</button></div>
  <div class="card stack"><h3 class="lbl">Historial</h3>
    <p class="li"><Piece piece="scallop" color="#d55e00" size={24} /><span>{A.ev}</span></p>
    <p class="li"><Piece piece="scallop" color="#d55e00" size={24} /><span>{A.out}</span></p></div>
  <div class="card stack cd"><h3 class="lbl">Una carta de Caja de Comunidad</h3><p>{A.card}</p></div>
{:else}
  <div class="grid">{#each J as j}<div class="card stack one"><h2>{j.name}</h2>{@render squares(j)}
    <dl><dt>Mientras estás</dt><dd>{j.hint}</dd><dt>El botón</dt><dd><span class="fake">{j.pay} · 50 ptas</span></dd><dt>La carta para salir</dt><dd>{j.card}</dd></dl></div>{/each}</div>
{/if}
</div>

<style>
  :global(footer), :global(header) { display: none !important; } :global(main) { padding-top: 0 !important; max-width: none !important; }
  .m { gap: 12px; padding: 12px 0; } h2, h3, p { margin: 0; } h2 { font-size: 1.25rem; } .bl { display: block; font-weight: 400; }
  fieldset { border: 0; padding: 0; margin: 0; min-width: 0; } legend { padding: 0; margin-bottom: 10px; }
  .opts { display: grid; gap: 8px; } .opts label { position: relative; display: flex; align-items: center; gap: 12px; padding: 10px 12px; margin: 0; }
  .lbl { font-weight: 800; font-size: .78rem; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); }
  .pv { display: grid; gap: 8px; } .sqs { display: flex; gap: 8px; } .sq { width: 96px; height: 92px; display: grid; place-items: center; align-content: center; gap: 6px; padding: 4px; text-align: center; background: var(--square-corner, var(--surface-2)); border: 2px solid var(--board-line, var(--line)); border-radius: 4px; color: var(--text); } .sq b { font-family: 'Oswald', sans-serif; font-size: .82rem; line-height: 1.1; text-transform: uppercase; }
   .act button { width: 100%; } .li :global(> :first-child) { flex: none; } .li { display: flex; gap: 8px; align-items: center; } .cd p { font-size: 1.05rem; }
  .grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 14px; } .one { align-content: start; gap: 12px; } dl { margin: 0; display: grid; gap: 4px; } dt { font-weight: 800; font-size: .76rem; text-transform: uppercase; color: var(--muted); margin-top: 6px; } dd { margin: 0; } .fake { display: inline-block; padding: 6px 12px; border: 2px solid var(--accent); border-radius: var(--radius-sm); font-weight: 800; color: var(--accent); }
</style>
