<script lang="ts">
  /* Página de paso para las láminas del BoyBerry entero (no va en la app): se copia a src/routes/zz-bb/+page.svelte.
     ?v=casillas | guino | bote | puertas | voz | fichas, con &l=gl en gallego. Usa los componentes y los textos de la app. */
  import { page } from '$app/state';
  import { api } from '$lib/api';
  import { dressPage } from '$lib/board-page';
  import BankruptNotice from '$lib/components/BankruptNotice.svelte';
  import Medal from '$lib/components/Medal.svelte';
  import PieceFrame from '$lib/components/PieceFrame.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import PrayerResult from '$lib/components/PrayerResult.svelte';
  import ProfileCover from '$lib/components/ProfileCover.svelte';
  import StreetlightsCard from '$lib/components/StreetlightsCard.svelte';
  import StreetlightsResult from '$lib/components/StreetlightsResult.svelte';
  import { es } from '$lib/i18n/es';
  import { gl } from '$lib/i18n/gl';
  import { i18n, loc, t } from '$lib/i18n/index.svelte';
  import { ptas } from '$lib/money';
  import type { Board } from '$lib/types';
  const v = page.url.searchParams.get('v') ?? 'casillas';
  let board = $state<Board | null>(null);
  api<Board>('/boards/boyberry').then((b) => { i18n.locale = page.url.searchParams.get('l') === 'gl' ? 'gl' : 'es'; board = b; });
  $effect(() => dressPage(board, true));
  const none = () => {};
  const other: Record<string, string> = { go: 'Cobras 200 ptas al pasar', jail: 'De visita, o de Cruising', free: 'No pasa nada: descansas', go_to_jail: 'Te vas de Cruising', community: 'Sacas una carta de Bote', chance: 'Sacas una carta de Guiño' };
  function does(e: any): string {
    const sq = (x: string) => loc(board!.squares.find((s) => s.id === x)?.short ?? null);
    switch (e.type) {
      case 'move_to': return `Vas a ${sq(e.target)}`;
      case 'move_to_nearest': return e.square_type === 'transit' ? 'Al transporte más cercano, doble' : 'Al servicio más cercano, dados × 10';
      case 'move_by': return `Atrás ${-e.steps} casillas`;
      case 'go_to_jail': return 'A Cruising';
      case 'get_out_card': return 'Carta para salir de Cruising';
      case 'collect': return `+${ptas(e.amount)}`;
      case 'collect_each': return `+${ptas(e.amount)} de cada cual`;
      case 'pay': return `−${ptas(e.amount)}`;
      case 'pay_each': return `−${ptas(e.amount)} a cada cual`;
      default: return `−${e.per_house} por casiña, −${e.per_hotel} por gloryhole`;
    }
  }
  /* cada texto propio del tablero, con datos de ejemplo */
  const P = (over = {}) => ({ who: 'Ana', sq: 'Cabina doble', group: 'Las cabinas', list: 'Cabina doble y Pestillo', n: 50, count: 3, level: 5, amount: 200, salary: 200, tip: 150, to: 'Bea', attempt: 2, lost: 340, time: '3 min', find: 'entre los cojines del sofá aparece justo lo que faltaba', pick: 0, deeds: 'le diste papel a quien lloraba y te colaste silbando', rent: 1215, saved: 607, ...over });
  const FAMILIES: [string, RegExp][] = [
    ['Casiñas y gloryholes', /^(narr\.hotel|game\.(rent_hotel|level)|ev\.(built|group_)|act\.|confirm\.sell|err\.(max|no_)|boards\.|home\.|ev\.repairs)/],
    ['Cruising', /^(game\.(pay_fine|in_jail)|ev\.(went_to|stayed|left_jail|paid\.jail))/], ['La Salida', /^(ev\.passed_go|hist\.go)/],
    ['Noche de cuarto oscuro', /streetlight|lamps|hospital/], ['Rezar a Lady Gaga', /pray/]
  ];
  const voice = $derived.by(() => {
    const d = (i18n.locale === 'gl' ? gl : es) as Record<string, unknown>, keys = Object.keys(d).filter((k) => /^(narr|ev|home|game\.(pay_fine|in_jail_hint)|pray\.(intro|soon)|confirm|act\.group_hotel|err|bankrupt)/.test(k) && k.endsWith('@boyberry') && !/you@/.test(k));
    const say = (k: string, o = {}) => (typeof d[k] === 'function' ? (d[k] as (p: unknown) => string)(P({ ...(/streetlights_picked|hotels|home/.test(k) ? { n: 2 } : {}), ...(/jail_fine/.test(k) ? { amount: 50 } : {}), ...o })) : String(d[k]));
    const all = keys.map((k) => ({ k, texts: [...new Set([say(k), ...(k.startsWith('narr.') ? [say(k, { pick: 1 })] : []), ...(/built|group_lev/.test(k) ? [say(k, { level: 3 })] : [])])] }));
    const left = new Set(all.map((x) => x.k));
    const out = FAMILIES.map(([name, re]) => ({ name, rows: all.filter((x) => re.test(x.k) && left.delete(x.k)) }));
    const base = (re: RegExp) => Object.keys(d).filter((k) => re.test(k)).map((k) => ({ k, texts: [t(k)] }));
    out.push({ name: 'El encuentro con Trakatrá y el cubata (sorpresa)', rows: ['ev.jail_encounter.small', 'ev.jail_encounter.medium', 'ev.jail_encounter.big', 'ev.jail_encounter.vip', 'ev.drink_used'].map((k) => ({ k, texts: [t(k, P({ sq: 'Cabina doble', tip: { small: 50, medium: 100, big: 200, vip: 500 }[k.split('.')[2]] ?? 0, drink: true }))] })) });
    out.push({ name: 'Lo que contesta Lady Gaga cuando quedan dos', rows: base(/^pray\.two\.(heard|silent)\.(?!title|body)[a-z]+$/) }, { name: 'De dónde sale el dinero del milagro', rows: base(/^pray\.find\.[a-z]+$/) });
    out.push({ name: 'La confesión antes de rezar', rows: Object.keys(d).filter((k) => /^pray\.q\.[a-z_]+$/.test(k)).map((k) => ({ k, texts: [`${t(k)} Lo bueno: ${t(`${k}.good`)}. Lo malo: ${t(`${k}.bad`)}.`] })) });
    const rest = all.filter((x) => left.has(x.k));
    return rest.length ? [...out, { name: 'Otros', rows: rest }] : out;
  });
  const PIECES: Record<string, string> = { berry: '#770439', fan: '#267d68', mirrorball: '#7591ab', cocktail: '#849800', mask: '#1b150c', lips: '#e9096b', padlock: '#37337c', aubergine: '#7e3dbc', peach: '#db7350', splash: '#3397d7', heel: '#ba0c11' };
  const ACH = ['trakatra', 'with_views', 'after_hours', 'closet', 'overbooking', 'maze', 'full_route', 'team_trakatra', 'tipsy'];
  const deck = $derived(board && (v === 'guino' || v === 'bote') ? board.decks[v === 'guino' ? 'chance' : 'community'] : null);
</script>

{#if board}
  <main data-ready class="zz">
    {#if v === 'casillas'}
      <h2 class="wide">Las 40 casillas, con su precio y su alquiler: sin construir y con gloryhole</h2>
      {#each board.groups as g, i (g.id)}
        <section class="group" style="--c: var(--g{i + 1}, {g.color})"><h3>{loc(g.name)}<small>cada casiña, {ptas(g.build_cost)}</small></h3>
          {#each board.squares.filter((s) => s.group === g.id) as s (s.id)}<div class="sq"><b>{loc(s.name)}</b><span>{ptas(s.price ?? 0)}</span><small>{s.rents?.[0]} a {ptas(s.rents?.[5] ?? 0)}</small></div>{/each}</section>
      {/each}
      <section class="group" style="--c: var(--accent-2)"><h3>Transportes</h3>
        {#each board.squares.filter((s) => s.type === 'transit') as s (s.id)}<div class="sq"><b>{loc(s.name)}</b><span>{ptas(s.price ?? 0)}</span><small>{s.rents?.[0]} a {ptas(s.rents?.[3] ?? 0)}</small></div>{/each}</section>
      <section class="group" style="--c: var(--accent-2)"><h3>Servicios</h3>
        {#each board.squares.filter((s) => s.type === 'utility') as s (s.id)}<div class="sq"><b>{loc(s.name)}</b><span>{ptas(s.price ?? 0)}</span><small>dados × 4 o × 10</small></div>{/each}</section>
      <section class="corners">
        {#each board.squares.filter((s, i, all) => !s.price && all.findIndex((x) => loc(x.name) === loc(s.name)) === i) as s (s.id)}
          <div class="sq"><b>{loc(s.name)}</b><small>{s.type === 'tax' ? `Pagas ${ptas(s.amount ?? 0)}` : other[s.type]}{s.type === 'chance' || s.type === 'community' ? '; hay tres casillas' : ''}</small></div>{/each}
      </section>
    {:else if deck}
      <h2 class="wide">{deck.cards.length} cartas de {loc(deck.name)}, cada una con dos frases</h2>
      {#each deck.cards as c, i (c.id)}
        <article class="cd" class:b={v === 'bote'}><small>{i + 1} · {does(c.effect)}</small><p>{loc(c.text)}</p>{#if c.alt}<hr /><p>{loc(c.alt)}</p>{/if}</article>
      {/each}
    {:else if v === 'puertas'}
      <h2 class="wide">Noche de cuarto oscuro, si no puedes pagar</h2>
      <div class="cell two"><StreetlightsCard amount={200} missing={190} to={null} busy={false} onpick={none} /></div>
      <div class="cell two"><BankruptNotice owed={200} had={10} to={null} transferred={0} hospital onclose={none} /></div>
      {#each ['generous', 'vip', 'fair'] as const as o (o)}<div class="cell three"><StreetlightsResult outcome={o} tip={150} onclose={none} /></div>{/each}
      <h2 class="wide">Noche de cuarto oscuro, por gusto</h2>
      <div class="cell three"><StreetlightsCard amount={0} missing={0} to={null} busy={false} onpick={none} free /></div>
      {#each ['generous', 'vip', 'fair', 'beaten', 'robbed'] as const as o (o)}<div class="cell three"><StreetlightsResult outcome={o} free tip={150} amount={200} lost={340} mortgaged={3} onclose={none} /></div>{/each}
      <h2 class="wide">Rezar a Lady Gaga (Perdón divino)</h2>
      <div class="cell two"><PrayerResult heard amount={200} find={t('pray.find.sofa')} to={null} onclose={none} /></div>
      <div class="cell two"><PrayerResult heard={false} amount={200} find="" to="Bea" onclose={none} /></div>
      <div class="cell two"><PrayerResult heard amount={200} find={t('pray.find.gran')} to={null} quip={t('pray.two.heard.company')} onclose={none} /></div>
      <div class="cell two"><PrayerResult heard={false} amount={200} find="" to="Bea" quip={t('pray.two.silent.seen')} onclose={none} /></div>
    {:else if v === 'voz'}
      <h2 class="wide">Todo lo que dice el juego en el BoyBerry (cada frase tiene también su versión en «tú»)</h2><div class="wide cols">{#each voice as f (f.name)}<section class="talk"><h3>{f.name}</h3><ul>{#each f.rows as r (r.k)}{#each r.texts as x (x)}<li>{x}</li>{/each}{/each}</ul></section>{/each}</div>
    {:else}
      <section class="wide"><h2>Once fichas propias</h2><div class="row">{#each Object.entries(PIECES) as [p, c] (p)}<figure><Piece piece={p} color={c} size={72} /><figcaption>{t(`piece.${p}`)}</figcaption></figure>{/each}</div></section>
      <section class="wide"><h2>Nueve logros, solo en el BoyBerry (los dos últimos, secretos y con tres niveles)</h2><div class="row">{#each ACH as a (a)}<figure class="ach"><Medal name={a} state="gold" size={92} /><figcaption><b>{t(`ach.${a}`)}</b>{t(`ach.${a}.how`)}</figcaption></figure>{/each}</div></section>
      <section class="wide"><h2>Lo que se gana con ellos</h2><div class="prizes">
        <figure><div class="cv"><ProfileCover cover="boyberry" color="#141a46" height={130} /></div><figcaption><b>Portada «{t('cover.boyberry')}»</b>{t('ach.overbooking')}</figcaption></figure>
        <figure><div class="cv"><ProfileCover cover="cortina" color="#fd0274" height={130} /></div><figcaption><b>Portada «{t('cover.cortina')}»</b>{t('ach.closet')}</figcaption></figure>
        <figure><div class="fr"><PieceFrame frame="neon" piece="lips" color="#e9096b" size={96} /></div><figcaption><b>Marco de neón</b>{t('ach.trakatra')}</figcaption></figure>
        <figure><div class="fr"><b class="ti">Ana<small>{t('title.after')}</small></b></div><figcaption><b>Título «{t('title.after')}»</b>{t('ach.after_hours')}</figcaption></figure>
      </div></section>
    {/if}
  </main>
{/if}

<style>
  :global(body > *), :global(#svelte) { background: var(--bg); }
  .zz { position: absolute; inset: 0 auto auto 0; z-index: 9999; width: 1200px; padding: 28px; background: var(--bg); color: var(--text); display: grid; grid-template-columns: repeat(12, 1fr); gap: 18px; align-items: start; }
  h2 { margin: 0 0 10px; font-size: 1.35rem; }
  .wide { grid-column: 1 / -1; }
  .group { grid-column: span 3; border-top: 12px solid var(--c); border-radius: 10px; }
  .group h3 { margin: 10px 0 8px; display: grid; } h3 small, .sq small { color: var(--muted); font-weight: 400; font-size: 0.9rem; }
  .sq { background: var(--surface-2); border-radius: 12px; padding: 10px 14px; margin-bottom: 8px; display: grid; gap: 2px; }
  .corners { grid-column: span 6; display: grid; grid-template-columns: repeat(2, 1fr); gap: 0 18px; padding-top: 58px; } .corners .sq { align-content: center; }
  .cd { grid-column: span 3; align-self: stretch; background: var(--surface-2); border: 3px solid var(--deck-a); border-radius: 16px; padding: 14px; display: grid; align-content: start; gap: 8px; text-align: center; }
  .cd.b { border-color: var(--deck-b); }
  .cd small { font-family: var(--f-label); text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); font-weight: 800; }
  .cd p { margin: 0; font-size: 1rem; line-height: 1.4; }
  .cd hr { width: 40%; margin: 2px auto; border: 0; border-top: 2px dashed var(--muted); }
  .cell { align-self: stretch; display: grid; } .two { grid-column: span 6; } .three { grid-column: span 4; }
  .cell :global(.overlay) { position: static; background: none; padding: 0; }
  .cell :global(.dialog), .cell :global(.card) { max-width: none; height: 100%; box-shadow: none; }
  .cols { columns: 2; column-gap: 24px; } .talk { margin-bottom: 20px; } h3 { margin: 0 0 8px; font-size: 1.1rem; break-after: avoid; } .talk li { break-inside: avoid; }
  .talk ul { margin: 0; padding: 0; list-style: none; } .talk li { margin-bottom: 6px; }
  .talk li { background: var(--surface-2); border-radius: 10px; padding: 7px 12px; font-size: 0.95rem; line-height: 1.35; }
  .row { display: flex; flex-wrap: wrap; gap: 18px 21px; }
  figure { margin: 0; display: grid; justify-items: center; gap: 6px; text-align: center; }
  figcaption { display: grid; font-size: 0.95rem; }
  .row { align-items: start; } .ach { width: 142px; align-content: start; }
  .prizes { display: grid; grid-template-columns: 1fr 1fr 0.6fr 0.6fr; gap: 22px; }
  .ti { display: grid; font-size: 1.4rem; } .ti small { font-size: 1rem; color: var(--muted); }
  .cv { width: 100%; border-radius: 12px; overflow: hidden; } .fr { height: 130px; display: grid; place-items: center; }
</style>
