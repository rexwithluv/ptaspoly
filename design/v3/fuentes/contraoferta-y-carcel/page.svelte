<script lang="ts">
  import { page } from '$app/state';
  import Icon from '$lib/icons/Icon.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import SquareChip from '$lib/components/SquareChip.svelte';
  import { groupColor } from '$lib/squares';
  import Item from './Item.svelte';
  import board from './board.json';
  const b = board as any, v = $derived(page.url.searchParams.get('v') ?? 'c1');
  const more = [['Tui', ['s03', 's04']], ['Centro de Vigo', ['s15']], ['Transporte', ['t02']]] as [string, string[]][];
  const sq = (id: string) => b.squares.find((x: any) => x.id === id);
  const PRE = [['Como siempre', 'dobles, 3 intentos y 50 ptas'], ['Escapada', '7 o más, 2 intentos y 50 ptas'], ['Noche larga', 'dobles, 5 intentos y 150 ptas']];
</script>

{#snippet who(size = 26)}<Piece piece="octopus" color="#0072b2" {size} />{/snippet}
{#snippet money(id: string, n: number, was: number | null, of: string)}
  <div class="money"><label class="lbl" for={id}>Pesetas</label>
    <div class="ml"><span class="st"><button class="plain" aria-label="Quitar 10">−</button><input {id} type="number" value={n} /><button class="plain" aria-label="Añadir 10">+</button></span>
    {#if was !== null}<span class="was"><Icon name="swap" size="1em" />antes {was}</span>{:else}<span class="small muted">de {of}</span>{/if}</div></div>
{/snippet}
{#snippet chip(id: string)}<SquareChip board={b} squareId={id} />{/snippet}

<div class="m stack">
{#if v[0] === 'c'}
  {@const ch = v !== 'c1'}
  <div class="card stack co">
    <div class="hdr"><h2>{@render who(30)} Contraoferta a Bea</h2><p class="muted small">Esto es lo que te ofrece. Cambia lo que quieras y envíaselo.</p></div>
    <div class="cols">
      <section><h3><Icon name="back" />Recibes</h3>
        <ul><Item id="s05" />{#if ch}<Item id="s04" tag="añadida" />{/if}</ul>
        {@render money('m1', ch ? 100 : 200, ch ? 200 : null, '1.240 ptas')}
        {#if v === 'c3'}
          <div class="add"><div class="ah"><b>Propiedades de Bea</b><button class="secondary small">Cerrar</button></div>
            {#each more as [g, ids]}<div class="grp"><span class="gname">{#if sq(ids[0]).group}<i style="--c:{groupColor(b, sq(ids[0]).group)}"></i>{:else}<Icon name="train" />{/if}{g}</span>
              <div class="tiles">{#each ids as id}<button class="plain tile" class:on={id === 's04'} style="--c:{groupColor(b, sq(id).group)}"><span>{sq(id).name.es}</span><span class="pr">{sq(id).price}</span>{#if id === 's04'}<Icon name="check" />{/if}</button>{/each}</div></div>{/each}
          </div>
        {:else}<button class="secondary addb"><Icon name="house" />Añadir algo de Bea</button>{/if}
      </section>
      <section><h3><Icon name="next" />Das</h3>
        <ul>{#if ch}<Item id="s16" tag="quitada" btn="deshacer" /><Item id="s09" tag="añadida" />{:else}<Item id="s16" />{/if}</ul>
        {@render money('m2', 0, null, '980 ptas')}
        <button class="secondary addb"><Icon name="house" />Añadir algo tuyo</button>
      </section>
    </div>
    {#if v !== 'c3'}
    <section class="chg" class:on={ch}><h3>Qué cambia</h3>
      {#if ch}<p>Pides también {@render chip('s04')} y 100 ptas menos. Das {@render chip('s09')} en vez de <span class="nw">{@render chip('s16')}.</span></p>
      {:else}<p class="muted">Nada todavía. Cambia algo para poder enviarla; si te vale así, acéptala.</p>{/if}</section>
    <label class="nt">Nota (opcional)<input maxlength="140" value={ch ? 'Porta do Sol no la suelto' : ''} /></label>
    <p class="small muted">Sustituye a la oferta de Bea: al enviarla, ya no podrás aceptar la suya.</p>
    <div class="row btns"><button disabled={!ch}><Icon name="swap" />Enviar contraoferta</button><button class="secondary">Cancelar</button></div>
    {/if}
  </div>
{:else if v === 'r1'}
  <article class="card offer"><div class="oh"><Piece piece="scallop" color="#d55e00" size={30} /><strong>Ana te hace una contraoferta</strong></div>
    <dl><div class="lane"><dt><Icon name="back" />Recibes</dt><dd><span class="l">{@render chip('s09')} <em class="t g">en vez de Porta do Sol</em></span></dd></div>
    <div class="lane"><dt><Icon name="next" />Das</dt><dd><span class="l">{@render chip('s05')}</span><span class="l">{@render chip('s04')} <em class="t g">nueva</em></span><span class="l"><b>100 ptas</b> <em class="t g">antes 200</em></span></dd></div></dl>
    <p class="note">«Porta do Sol no la suelto»</p>
    <p class="small muted">Sustituye a la oferta que le hiciste.</p>
    <div class="row"><button class="small">Aceptar</button><button class="small secondary">Rechazar</button><button class="small secondary">Contraoferta</button></div></article>
  <div class="card stack"><h3 class="lbl">Anteriores</h3>
    <div class="pa"><div class="oh"><Piece piece="scallop" color="#d55e00" size={24} /><b>Ana</b><span class="bd"><Icon name="swap" />Con contraoferta</span></div>
      <p>Recibías {@render chip('s16')}</p><p>Dabas {@render chip('s05')} y 200 ptas</p></div>
    <div class="pa"><div class="oh"><Piece piece="barnacle" color="#009e73" size={24} /><b>Cris</b><span class="bd ok"><Icon name="check" />Aceptado</span></div>
      <p>Recibiste {@render chip('t02')}</p><p>Diste 230 ptas</p></div></div>
{:else if v[0] === 'j' && v !== 'jg'}
  <div class="card stack"><h2>Reglas de la casa</h2>
    <label class="check rl"><input type="checkbox" /><span><strong><Icon name="night" /> Noche de farolas</strong><span class="small muted bl">Al caer en Cruising, eliges una farola.</span></span></label>
    <fieldset><legend><strong><Icon name="taxi" /> Volver de Cruising</strong></legend>
      <div class="seg">{#each PRE as [n, d], i}{@const on = v === 'j1' ? i === 0 : v === 'j2' ? i === 1 : false}<label class="choice" class:on><input type="radio" name="j" checked={on} /><strong>{n}</strong><span class="small">{d}</span></label>{/each}</div></fieldset>
    <details open={v === 'j3'}><summary>A mano <span class="muted small">tirada, intentos y taxi</span></summary>
      <div class="hand"><label>Se sale con<select><option>{v === 'j3' ? '9 o más' : 'Dobles'}</option></select></label>
      <label>Intentos<select><option>{v === 'j3' ? '4' : '3'}</option></select></label>
      <label>Taxi<select><option>{v === 'j3' ? '100 ptas' : '50 ptas'}</option></select></label></div>
      <p class="muted small">Dobles sale 1 de cada 6 veces; 9 o más, 1 de cada 4; 7 o más, algo más de la mitad. Si se acaban los intentos, se paga el taxi y se sale igual.</p></details></div>
{:else if v === 'jg'}
  <div class="card stack act"><h2>Te toca</h2><p>Estás de Cruising. Saca <b>7 o más</b>, paga el taxi o usa una carta.</p><p class="small muted"><Icon name="dice" /> Te queda un intento. Si fallas, pagas el taxi y sales.</p>
    <button><Icon name="dice" />Tirar los dados</button><div class="two"><button class="secondary">Pagar el taxi (50 ptas)</button><button class="secondary">Usar carta</button></div></div>
{/if}
</div>

<style>
  :global(footer), :global(header) { display: none !important; } :global(main) { padding-top: 0 !important; }
  .m { gap: 12px; padding: 12px 0; } h2, h3, p { margin: 0; } h2 { font-size: 1.25rem; display: flex; align-items: center; gap: 8px; } h3 { font-size: 1rem; display: flex; align-items: center; gap: 6px; } .hdr p { margin-top: 4px; }
  .co { container-type: inline-size; gap: 14px; } .cols { display: grid; gap: 16px; } @container (min-width: 620px) { .cols { grid-template-columns: 1fr 1fr; } }
  section { display: grid; gap: 8px; align-content: start; min-width: 0; } ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
  .lbl { font-weight: 800; font-size: .78rem; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); }
  .money { display: grid; gap: 4px; } .ml { display: flex; align-items: center; gap: 10px; }
  .st { display: inline-flex; border: 1.5px solid var(--line); border-radius: var(--radius-sm); overflow: hidden; } .st button { width: 44px; min-height: 44px; display: grid; place-items: center; background: var(--surface-2) !important; color: var(--text) !important; font-size: 1.25rem; font-weight: 800; }
  .st input { width: 84px; min-height: 44px; margin: 0; border: 0; border-radius: 0; text-align: center; font-family: var(--f-num); font-weight: 800; appearance: textfield; }
  .was { display: inline-flex; gap: 4px; align-items: center; font-weight: 800; font-size: .85rem; color: var(--good); }
  .addb { justify-self: start; } .chg { padding: 12px; border: 2px dashed var(--line); border-radius: var(--radius-sm); } .chg.on { border: 2px solid var(--accent); } .chg p { line-height: 1.7; } .nt { margin: 0; }
  .btns { gap: 8px; flex-wrap: nowrap; } .btns button { padding-inline: 14px; } .btns button:first-child { flex: 1; } .nw { white-space: nowrap; }
  .add { display: grid; gap: 10px; padding: 10px; border: 1.5px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-2); } .ah { display: flex; justify-content: space-between; align-items: center; }
  .grp { display: grid; gap: 4px; } .gname { display: flex; gap: 6px; align-items: center; font-size: .78rem; font-weight: 800; color: var(--muted); } .gname i { width: 10px; height: 12px; border-radius: 2px; background: var(--c); }
  .tiles { display: flex; flex-wrap: wrap; gap: 6px; } .tile { flex: 1 1 140px; display: flex !important; align-items: center; gap: 8px; min-height: 44px; padding: 4px 10px 4px 14px; border: 1.5px solid var(--line) !important; border-left: 7px solid var(--c) !important; border-radius: var(--radius-sm); background: var(--surface) !important; color: var(--text) !important; font-weight: 700; font-size: .88rem; } .tile span:first-child { flex: 1; text-align: left; } .tile.on { border-color: var(--text) !important; border-left-color: var(--c) !important; } .pr { color: var(--muted); font-weight: 800; }
  .offer { display: grid; gap: 10px; border: 2px solid var(--accent); } .oh { display: flex; align-items: center; gap: 8px; } dl { margin: 0; display: grid; gap: 6px; } .lane { display: grid; grid-template-columns: 6.5em 1fr; gap: 8px; padding: 10px 8px; border-radius: var(--radius-sm); background: var(--surface-2); } dt { display: flex; align-items: center; gap: 4px; font-size: .78rem; font-weight: 800; text-transform: uppercase; color: var(--muted); align-self: start; } dd { margin: 0; display: grid; gap: 6px; } .l { display: flex; flex-wrap: wrap; gap: 4px 8px; align-items: center; } .t { font-style: normal; font-size: .82rem; font-weight: 800; color: var(--good); }
  .note { font-style: italic; color: var(--muted); } .pa { display: grid; gap: 4px; padding: 10px; border: 1px solid var(--line); border-radius: var(--radius-sm); font-size: .92rem; } .bd { margin-left: auto; display: inline-flex; gap: 4px; align-items: center; font-size: .78rem; font-weight: 800; } .ok { color: var(--good); }
  .rl { display: flex; gap: 10px; align-items: flex-start; } .rl input { width: 22px; height: 22px; margin: 2px 0 0; flex: none; } .bl { display: block; font-weight: 400; } fieldset { border: 0; padding: 0; margin: 0; min-width: 0; } legend { padding: 0; margin-bottom: 8px; } .seg { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; } .seg label { position: relative; display: grid; justify-items: center; align-content: start; text-align: center; gap: 2px; padding: 8px 4px; margin: 0; } .seg .small { line-height: 1.25; }
  .hand { display: grid; grid-template-columns: repeat(auto-fit, minmax(92px, 1fr)); gap: 10px; margin: 8px 0; } .hand label { font-weight: 700; font-size: .9rem; } .two { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
</style>
