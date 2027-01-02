<script lang="ts">
  /* Bench for the pictures: never part of the app. ?v=icons|first|deeds|room|wait|ariana|badgyal|mia */
  import { page } from '$app/state';
  import { dressPage } from '$lib/board-page';
  import Piece from '$lib/components/Piece.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { ICONS, WHO } from './idolas';
  const v = page.url.searchParams.get('v') ?? 'icons';
  $effect(() => dressPage({ id: 'boyberry', voice: 'boyberry', jail: null }, true));
  const PICK: [string, string][] = [['mia', 'mia1'], ['badgyal', 'badgyal1'], ['ariana', 'ariana1'], ['gaga', 'gaga']];
  const SAYS: Record<string, [string, string, string, string]> = {
    mia: ['mia1', 'Mia Skylar te ha escuchado', '«Un licor café para el susto y esto lo pago yo: va “CON COLA”.»', 'Amén, reina'],
    badgyal: ['badgyal1', 'Bad Gyal te ha escuchado', '«Hoy no te quedas “Sin carné”. Empeña “La joia”, paga y vuelve a la pista.»', 'Amén, reina'],
    ariana: ['ariana1', 'Ariana Grande no coge el teléfono', '«¿Otra vez sin dinero? “thank u, next”.»', 'Vaya']
  };
  const DRAW: [string, [string, string, string][]][] = [
    ['Ariana Grande', [['ariana1', '1', 'La coleta'], ['ariana2', '2', 'La luna']]],
    ['Bad Gyal', [['badgyal1', '1', 'La joya, por «La joia»'], ['badgyal2', '2', 'El aro']]],
    ['Mia Skylar', [['mia1', '1', 'La vieira, por el Camino'], ['mia2', '2', 'Licor café'], ['mia3', '3', 'La segunda carrera']]],
    ['Lady Gaga', [['gaga', '', 'La que ya está']]]
  ];
  const MORE = [['madonna', 'Madonna'], ['britney', 'Britney Spears'], ['beyonce', 'Beyoncé'], ['rosalia', 'Rosalía'], ['carra', 'Raffaella Carrà'], ['tanxu', 'Tanxugueiras']];
</script>

{#snippet ic(k: string, size: string)}<svg class="icon" viewBox="0 0 24 24" width={size} height={size} aria-hidden="true">{@html ICONS[k]}</svg>{/snippet}
{#snippet choices(on: string)}
  <div class="idols">{#each PICK as [id, k] (id)}<label class="choice" class:on={id === on}><input type="radio" name="idol" checked={id === on} />{@render ic(k, '3.2em')}<span>{WHO[id]}</span></label>{/each}</div>
{/snippet}

<div class="lab" class:wide={v === 'icons'} id="lab">
{#if v === 'icons'}
  <div class="draw">{#each DRAW as [name, list] (name)}<section class="card" style="grid-column: span {list.length}"><h2>{name}</h2><div class="opts" style="--n:{list.length}">{#each list as [k, n, what] (k)}<div>{@render ic(k, '6em')}<b>{n}</b><span>{what}</span><button>{@render ic(k, '1.25em')} Rezar</button></div>{/each}</div></section>{/each}</div>
  <section class="card more"><h2>Por si quieres más</h2><div class="opts" style="--n:6">{#each MORE as [k, n] (k)}<div>{@render ic(k, '4.6em')}<b>{n}</b></div>{/each}</div></section>
{:else if v === 'first'}
  <div class="card stack pray">
    <div class="top">{@render ic('mia1', '3.2em')}<h2>{t('pray.title')}</h2><p class="small muted">{t('pray.owe', { amount: 1400, to: 'Uxía' })}</p></div>
    <h3>¿A quién le rezas?</h3>
    {@render choices('mia')}
    <div class="foot"><button>Confesarme</button><button class="quiet">{t('pray.decline')}</button></div>
    <p class="small muted">Escucha igual una que otra: cambia quién te contesta y lo que te dice.</p>
  </div>
{:else if v === 'room'}
  <div class="card stack room">
    <h2>En la sala</h2>
    <div class="row"><Piece piece="octopus" color="#0072b2" size={44} ring title="" /><div><b>Ana</b><p class="small muted">Reza a Mia Skylar</p></div></div>
    <div class="row"><Piece piece="queimada" color="#7b3f9e" size={44} ring title="" /><div><b>Uxía</b><p class="small muted">Reza a Bad Gyal</p></div></div>
    <h3>Tu ídola para esta partida</h3>
    {@render choices('mia')}
    <p class="small muted">Te hará falta si un día no puedes pagar.</p>
  </div>
{:else if v === 'wait'}
  <div class="card praying">{@render ic('badgyal1', '2.6em')}<div><h2>Uxía le está rezando a Bad Gyal</h2><p class="clock">7:42</p><p class="small">Bad Gyal contesta en unos minutos. Sus turnos se saltan.</p></div></div>
{:else if SAYS[v]}
  {@const [k, title, says, ok] = SAYS[v]}
  <div class="card stack result">{@render ic(k, '5em')}<h2>{title}</h2><p class="quip">{says}</p>
    <p>{v === 'ariana' ? 'Cuando vuelva tu turno, tu deuda de 1.400 ptas con Uxía se cobra como siempre.' : t('pray.heard.body', { amount: 1400, to: 'Uxía', find: t(v === 'mia' ? 'pray.find.scratch' : 'pray.find.gran') })}</p><button>{ok}</button></div>
{/if}
</div>

<style>
  .lab { width: 390px; padding: 14px; background: var(--bg); }
  .lab.wide { width: 1500px; padding: 24px; display: grid; gap: 20px; }
  .icon { flex: none; } p, h2, h3 { margin: 0; }
  .draw { display: grid; grid-template-columns: repeat(8, 1fr); gap: 20px; }
  .opts { display: grid; grid-template-columns: repeat(var(--n), 1fr); gap: 12px; margin-top: 14px; }
  .opts > div { display: grid; justify-items: center; align-content: start; gap: 6px; text-align: center; }
  .opts b { font-size: 1.15rem; min-height: 1.3em; } .opts button { margin-top: 6px; display: inline-flex; gap: 8px; align-items: center; } .opts span { min-height: 2.6em; line-height: 1.3; }
  .pray, .praying, .result { border-left: 6px solid var(--icon-2); }
  .top { display: grid; justify-items: center; text-align: center; gap: 4px; }
  .idols { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .idols .choice { display: grid; justify-items: center; gap: 6px; padding: 12px 6px 10px; text-align: center; }
  .foot { display: flex; gap: 10px; }
  .pray, .room, .result { display: grid; gap: 14px; }
  .row { display: flex; gap: 12px; align-items: center; }
  .praying { display: flex; gap: 12px; } .praying h2 { font-size: 1.05rem; } .clock { font-weight: 700; margin: 4px 0; }
  .result { gap: 8px; justify-items: center; text-align: center; } .quip { font-size: 1.15rem; font-style: italic; line-height: 1.35; margin: 8px 0; text-wrap: balance; }
</style>
