<script lang="ts">
  /* Página de paso para la lámina de Trakatrá y Lady Gaga (no va en la app): se copia a src/routes/zz-tr/+page.svelte, con la captura de
     partida.mjs en static/zz/tablero.png. Usa los componentes y los textos de la app. */
  import { api } from '$lib/api';
  import { dressPage } from '$lib/board-page';
  import EncounterReveal from '$lib/components/EncounterReveal.svelte';
  import Medal from '$lib/components/Medal.svelte';
  import Podium from '$lib/components/Podium.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import type { Board } from '$lib/types';
  let board = $state<Board | null>(null);
  api<Board>('/boards/boyberry').then((b) => (board = b));
  $effect(() => dressPage(board, true));
  const none = () => {}, P = { who: 'Ana', amount: 230, to: 'Bea' };
  const TIPS: [string, number, number, boolean][] = [['small', 50, 9, false], ['medium', 100, 6, true], ['big', 200, 4, true], ['vip', 500, 1, false]];
  const Q = ['purse', 'wallet', 'bus_seat', 'exam', 'change', 'kitten', 'lost_child', 'neighbour', 'tip', 'car_scratch', 'blood', 'lottery'];
  const HEARD = ['cats', 'adam', 'queue', 'company', 'final'], SILENT = ['winner', 'somebody', 'home', 'seen', 'popcorn'];
  const FINDS = ['note', 'coat', 'sofa', 'gran', 'scratch', 'book', 'piggy', 'wash'];
  const rows = [['Ana', 'mirrorball', '#fd0274', 4120], ['Bea', 'lips', '#c0ed21', 1860], ['Cruz', 'padlock', '#03b4d9', 640]].map(([name, piece, color, worth], i) => ({ participant_id: `p${i}`, place: i + 1, worth, p: { id: `p${i}`, name, piece, color, is_me: !i } })) as any;
</script>
{#if board}
<main class="zz" data-ready>
  <section class="six"><h2>1 · Sales de Cruising y te encuentras con Trakatrá</h2>
    <img class="tab" src="/zz/tablero.png" alt="" />
    <p class="note">El tablero, en una partida de verdad: arriba a la derecha, «¡Apagón!»; a la izquierda, el cubata junto a la ficha.</p></section>
  <section class="six tips">
    {#each TIPS as [k, tip, n, drink] (k)}<div class="cell"><b>{tip} ptas · {n} de cada 20</b><EncounterReveal text={t(`ev.jail_encounter.${k}.you`, { tip, drink })} {drink} onclose={none} /></div>{/each}
    <p class="note">Sale 1 de cada 10 veces que dejas Cruising. El cubata, en la mitad de los encuentros, con cualquier propina.</p>
  </section>

  <h2 class="wide">2 · Rezar a Lady Gaga: elige dibujo</h2>
  {#each ['gaga', 'gaga-b'] as ic, i (ic)}
    <section class="six pick"><h3>{'AB'[i]} · {i ? 'Solo las gafas y el rayo' : 'Flequillo, gafas y rayo'}</h3>
      <div class="trio">
        <div class="card"><Icon name={ic} size="6em" /><strong>{t('pray.praying.title')}</strong><small>{t('pray.left', { time: '3 min' })}</small></div>
        <div class="card"><Icon name={ic} size="6em" /><strong>{t('pray.heard.title')}</strong><small>{t('pray.heard.body', { ...P, find: t('pray.find.scratch') })}</small><span class="btn">{t('pray.heard.ok')}</span></div>
        <div class="card"><Icon name={ic} size="6em" /><strong>{t('pray.silent.title')}</strong><small>{t('pray.silent.body', P)}</small><span class="btn">{t('pray.silent.ok')}</span></div>
      </div></section>
  {/each}
  <section class="four"><h3>Quedan dos y dice que sí</h3><ul>{#each HEARD as k (k)}<li>{t(`pray.two.heard.${k}`)}</li>{/each}</ul></section>
  <section class="four"><h3>Quedan dos y dice que no</h3><ul>{#each SILENT as k (k)}<li>{t(`pray.two.silent.${k}`)}</li>{/each}</ul></section>
  <section class="four"><h3>De dónde sale el dinero</h3><ul class="tight">{#each FINDS as k (k)}<li>{t(`pray.find.${k}`)}</li>{/each}</ul></section>

  <h2 class="wide">3 · La confesión: ¿qué haces?</h2>
  {#each Q as q (q)}<section class="four conf"><strong>{t(`pray.q.${q}`)}</strong><p><Icon name="check" size="18px" /> {t(`pray.q.${q}.good`)}</p><p><Icon name="close" size="18px" /> {t(`pray.q.${q}.bad`)}</p></section>{/each}

  <section class="seven"><h2>4 · El podio, en el escenario</h2><div class="card pod"><Podium {rows} colors={['#fd0274', '#c0ed21', '#03b4d9']} stage /></div></section>
  <section class="five"><h2>5 · Dos logros secretos, con tres niveles</h2>
    {#each [['team_trakatra', '1, 3 y 10 encuentros'], ['tipsy', '1, 3 y 5 cubatas']] as [k, n] (k)}
      <div class="ach"><Medal name={k} state="gold" size={104} /><div><strong>{t(`ach.${k}`)}</strong><span>{n}</span><small>Premio del último: título «{t(`title.${k}`)}»</small></div></div>
    {/each}</section>
</main>
{/if}
<style>
  :global(body > *), :global(#svelte) { background: var(--bg); }
  .zz { position: absolute; inset: 0 auto auto 0; z-index: 9999; width: 1300px; padding: 28px; background: var(--bg); color: var(--text); display: grid; grid-template-columns: repeat(12, 1fr); gap: 18px; align-items: start; }
  h2 { margin: 6px 0 10px; font-size: 1.6rem; } h3 { margin: 0 0 8px; font-size: 1.15rem; }
  .wide { grid-column: 1 / -1; margin-bottom: 0; } .six { grid-column: span 6; } .four { grid-column: span 4; } .seven { grid-column: span 7; } .five { grid-column: span 5; }
  .tab { width: 100%; border-radius: 12px; display: block; } .note { margin: 10px 0 0; color: var(--muted); font-size: 1rem; }
  .tips { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; } .tips .note { grid-column: 1 / -1; margin: 0; }
  .cell b { display: block; margin-bottom: 6px; } .cell :global(.overlay) { position: static; background: none; padding: 0; } .cell :global(.scene) { height: 128px !important; } .cell :global(h2) { font-size: 1.7rem; }
  .cell :global(.dialog) { box-shadow: none; }
  .trio { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; } .trio .card { margin: 0; padding: 16px 10px; display: grid; gap: 8px; justify-items: center; align-content: start; text-align: center; box-shadow: none; }
  .trio small { font-size: 0.92rem; line-height: 1.35; } .btn { background: var(--accent); color: var(--accent-ink); border-radius: 10px; padding: 6px 14px; font-weight: 800; }
  ul { margin: 0; padding: 0; list-style: none; display: grid; gap: 7px; } li, .conf { background: var(--surface-2); border-radius: 10px; padding: 9px 13px; font-size: 1rem; line-height: 1.35; } .tight li { padding: 5px 12px; font-size: 0.92rem; }
  .conf { align-self: stretch; padding: 13px 15px; } .conf p { margin: 7px 0 0; }
  .pod { margin: 0; box-shadow: none; } .ach { display: flex; gap: 16px; align-items: center; background: var(--surface-2); border-radius: 12px; padding: 16px; margin-bottom: 12px; } .ach div { display: grid; gap: 2px; } .ach strong { font-size: 1.3rem; } .ach small { color: var(--muted); font-size: 0.95rem; }
</style>
