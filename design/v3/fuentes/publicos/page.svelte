<script lang="ts">
  /* Boceto de la portada (a, b), de la bienvenida (w): /login/lamina?v=a */
  import { page } from '$app/state';
  import Icon from '$lib/icons/Icon.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import Board from '$lib/components/Board.svelte';
  import BoardPreview from '$lib/components/BoardPreview.svelte';
  import Dice from '$lib/components/Dice.svelte';
  import Plaza from '$lib/components/Plaza.svelte';
  import PushSetup from '$lib/components/PushSetup.svelte';
  import { ANA, BEA, CRIS, DANI } from '$lib/components/help/people';
  import { APP_NAME } from '$lib/brand';
  import board from './board.json';
  import usc from './usc.json';
  const v = $derived(page.url.searchParams.get('v') ?? 'a');
  const P = [ANA, BEA, CRIS].map((p, i) => ({ ...p, id: i, engine_id: `p${i}`, is_me: i === 0, status: 'active' }));
  const own = (o: string, level = 0) => ({ owner: o, level, mortgaged: false });
  const st = { rules: { salary: 200 }, players: P.map((p, i) => ({ id: p.engine_id, cash: 900 })), current: 0,
    properties: Object.fromEntries(board.squares.filter((s) => 'price' in s && s.price).map((s) => [s.id, { owner: null, level: 0, mortgaged: false }])) } as any;
  Object.assign(st.properties, { s03: own('p0', 2), s04: own('p0', 2), s05: own('p0', 1), s12: own('p1'), s13: own('p1'), t01: own('p2'), s18: own('p2'), s01: own('p1', 5), s02: own('p1', 4) });
  const at = { p0: 24, p1: 6, p2: 33 };
  const plaza = { more: 0, people: [BEA, CRIS, DANI, ANA].map((p, i) => ({ id: i + 3, ...p, address: 'n', friend: true, waits: i === 0 ? { id: 'x', name: 'Os xoves' } : null, shared: null, says: [null, 'built', 'auction_won', null][i] })) } as any;
  const noon = new Date(2026, 5, 6, 12, 0).getTime();
</script>

{#snippet tone(kind: 'all' | 'spicy')}<span class="tone"><svg width="18" height="18" aria-hidden="true"><use href={kind === 'all' ? '#i-people' : '#l-pepper'} /></svg>{kind === 'all' ? 'Para todo el público' : 'Subidito de tono'}</span>{/snippet}
<svg width="0" height="0" style="position:absolute"><symbol id="l-pepper" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" style="stroke-width:var(--icon-sw)" stroke-linecap="round" stroke-linejoin="round"><path d="M8.500 8.200c-2 6.300-.5 10.800 6.500 12.300 2 .4 4-.3 4.500-1.500-4.500-.5-6-4.500-5.300-10.300C13 7.300 10 7.200 8.500 8.200z" style="fill:var(--icon-2)"/><path d="M7.500 9.300c1.300-2 5.500-2 7.700.200M11.300 7.600c0-2.200-.8-3.600-2.600-4.300"/></g></symbol></svg>

{#snippet go()}
  <div class="go"><a class="btn big" href="#x">Pide acceso</a><a class="btn big secondary" href="#x">Entrar</a></div>
  <p class="code"><a class="btn quiet small" href="#x"><Icon name="ticket" />Tengo un código de invitación</a></p>
{/snippet}
{#snippet free()}<ul class="free">{#each ['Gratis', 'Sin anuncios', 'Sin dinero real'] as x}<li><Icon name="check" size="18px" />{x}</li>{/each}</ul>{/snippet}

{#if v === 'w'}
  <div class="narrow stack m">
    <div class="center"><svg width="80" height="80" aria-hidden="true"><use href="#i-logo" /></svg><h1>¡Te damos la bienvenida!</h1><p>Aquí cada quien juega su turno cuando puede. Te avisamos cuando te toque.</p></div>
    <div class="card stack learn">
      <h2><Icon name="dice" /> Aprende jugando</h2>
      <div class="trio" aria-hidden="true">{#each [ANA, BEA, CRIS] as p, i}<span><Piece piece={p.piece} color={p.color} size={44} ring /><b>{['Tú', 'Xurxo', 'Antía'][i]}</b>{#if i}<small class="muted">bot</small>{/if}</span>{/each}</div>
      <p>Una partida de práctica con dos bots que contestan al momento. Te contamos cada cosa la primera vez que pasa.</p>
      <p class="muted small">Diez rondas. No cuenta para tus números ni para los logros, y la dejas cuando quieras.</p>
      <button class="big">Jugar una de práctica</button>
      <button class="secondary">Ahora no</button>
    </div>
    <div class="card stack"><h2>Cómo recibir avisos</h2><PushSetup /></div>
  </div>
{:else}
  <div class="m front {v}">
    {#if v === 'a'}
      <section class="hero">
        <div class="say">
          <h1>Compra calles, construye casiñas y arruina a tu gente</h1>
          <p>Un juego de mesa por turnos, en castellano y en gallego. Cada quien juega cuando puede: no hace falta quedar a una hora.</p>
          {@render go()}{@render free()}
        </div>
        <div class="show" aria-hidden="true">
          <Board board={board as any} state={st} participants={P as any} positions={at} activeId="p0" onselect={() => {}}>
            {#snippet center()}<div class="mid"><svg width="52" height="52"><use href="#i-logo" /></svg><b>{APP_NAME}</b><Dice roll={[4, 2]} rolling={false} /><p>Bea cae en Corredoira y te paga 110 ptas</p></div>{/snippet}
          </Board>
        </div>
      </section>
    {:else}
      <section class="hero b">
        <Plaza {plaza} now={noon} />
        <div class="say">
          <h1>La plaza de siempre, para jugar con tu gente</h1>
          <p>Comprad calles, construid casiñas y arruinaos con cariño. Cada quien juega su turno cuando puede: no hace falta quedar a una hora.</p>
          {@render go()}{@render free()}
        </div>
      </section>
    {/if}

    <section><h2>Así funciona</h2>
      <ol class="how">
        <li class="card"><span class="pic"><span class="pv"><BoardPreview squares={board.squares as any} groups={board.groups} emblem="church" board="default" /></span></span><div><b>1. Crea una partida</b><p>Elige el tablero y las reglas de la casa.</p></div></li>
        <li class="card"><span class="pic trio">{#each [ANA, BEA, CRIS, DANI] as p}<Piece piece={p.piece} color={p.color} size={36} ring />{/each}</span><div><b>2. Invita a tu gente</b><p>Con un enlace. De 2 a 6, y si falta alguien, un bot.</p></div></li>
        <li class="card"><span class="pic"><span class="ding"><svg width="30" height="30"><use href="#i-logo" /></svg><span><b>¡Te toca!</b><small>Os xoves · Bea ya jugó</small></span></span></span><div><b>3. Juega cuando puedas</b><p>Te avisamos cuando te toque. Un turno lleva un momento.</p></div></li>
      </ol>
    </section>

    <section><h2>Elige tablero</h2>
      <div class="two">
        <div class="card bd"><span class="pv"><BoardPreview squares={board.squares as any} groups={board.groups} emblem="church" board="default" /></span><div><b>Diócesis Tui-Vigo</b><p>De la Corredoira a la Rúa do Príncipe, con sus cartas y su retranca.</p>{@render tone('spicy')}</div></div>
        <div class="card bd"><span class="pv"><BoardPreview squares={usc.squares as any} groups={usc.groups} emblem="cap" board="usc" /></span><div><b>Campus USC (Santiago)</b><p>Matrículas, becas y revisión de exámenes.</p>{@render tone('all')}</div></div>
      </div>
    </section>

    <section class="card last"><h2>¿Jugamos?</h2>{@render go()}<p class="small"><a href="#x">Cómo se juega</a> · <a href="#x">Novedades</a></p></section>
  </div>
{/if}

<style>
  .front { max-width: 1080px; margin: 0 auto; padding: 16px; display: grid; gap: 28px; }
  .front h1 { margin: 0; font-size: clamp(1.9rem, 1.2rem + 3vw, 3rem); line-height: 1.08; text-wrap: balance; }
  .front h2 { margin: 0 0 12px; } p { margin: 0; }
  .hero { display: grid; gap: 20px; }
  .say { display: grid; gap: 14px; font-size: 1.1rem; min-width: 0; }
  .go { display: flex; flex-wrap: wrap; gap: 10px; } .go .btn { flex: 1 1 140px; text-align: center; justify-content: center; }
  .free { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 1rem; font-weight: 700; } .free li { display: flex; gap: 5px; align-items: center; color: var(--good); }
  .mid { height: 100%; display: grid; place-content: center; justify-items: center; font-family: var(--f-display); font-size: 1.5rem; gap: 6px; text-align: center; } .mid p { font-family: var(--f-body, inherit); font-size: 1rem; line-height: 1.2; max-width: 12em; }
  .how, .two { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
  .how li { display: grid; grid-template-columns: 118px minmax(0, 1fr); gap: 14px; align-items: center; margin: 0; }
  .pic { min-height: 84px; display: grid; place-items: center; } .pic .pv { width: 84px; }
  .pic.trio { display: grid; grid-template-columns: auto auto; gap: 6px; place-content: center; }
  .ding { display: flex; gap: 6px; align-items: center; border: 1.5px solid var(--control); border-radius: var(--radius-sm); padding: 7px; background: var(--surface-2); line-height: 1.15; font-size: 0.85rem; } .ding svg { flex: none; } .ding small { display: block; color: var(--muted); }
  .bd { margin: 0; display: grid; grid-template-columns: 112px minmax(0, 1fr); gap: 14px; align-items: center; } .bd > div { display: grid; gap: 6px; justify-items: start; }
  .tone { display: inline-flex; align-items: center; gap: 6px; border: 1.5px solid var(--control); border-radius: var(--radius-sm); padding: 2px 8px; font-size: 0.92rem; font-weight: 700; background: var(--surface-2); }
  .last { display: grid; gap: 12px; margin: 0; } .last h2 { margin: 0; }
  .learn .trio { display: flex; justify-content: center; gap: 22px; } .learn .trio span { display: grid; justify-items: center; gap: 4px; font-size: 0.92rem; }
  .learn { border-width: 2px; border-color: var(--accent); } .learn > button { width: 100%; } .learn h2 { display: flex; gap: 8px; align-items: center; margin: 0; }
  @media (min-width: 900px) {
    .front { padding: 28px 24px; gap: 36px; }
    .hero.hero { grid-template-columns: minmax(0, 1fr) minmax(0, 500px); gap: 40px; align-items: center; }
    .hero.b { grid-template-columns: minmax(0, 1fr); } .hero.b .say { max-width: 720px; margin: 0 auto; text-align: center; justify-items: center; } .hero.b .go { width: 420px; }
    .how { grid-template-columns: repeat(3, minmax(0, 1fr)); } .how li { grid-template-columns: minmax(0, 1fr); text-align: center; align-content: start; } .pic { min-height: 100px; }
    .two { grid-template-columns: 1fr 1fr; }
    .last { justify-items: center; text-align: center; } .last .go { width: 420px; }
  }
</style>
