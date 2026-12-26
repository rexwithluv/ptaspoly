<script lang="ts">
  /*
   * The front page (v3): what somebody without an account sees at the address of the game. A board in
   * the middle of a move, how it works, the boards, and the ways in. Never the ones for adults: the
   * server does not send them (routers/public.py). The words and the buttons do not wait for the boards.
   */
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { api } from '$lib/api';
  import { APP_NAME } from '$lib/brand';
  import Board from '$lib/components/Board.svelte';
  import BoardPreview from '$lib/components/BoardPreview.svelte';
  import Dice from '$lib/components/Dice.svelte';
  import { ANA, BEA, CRIS, DANI } from '$lib/components/help/people';
  import Piece from '$lib/components/Piece.svelte';
  import ToneBadge from '$lib/components/ToneBadge.svelte';
  import { askDoor, door } from '$lib/door.svelte';
  import { loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { session } from '$lib/session.svelte';
  import type { Board as BoardData, GameState, Participant, Tone } from '$lib/types';

  type Shown = BoardData & { tone: Tone };
  let boards = $state<Shown[] | null>(null);
  let failed = $state(false);
  onMount(async () => {
    askDoor();
    try {
      boards = await api<Shown[]>('/public/boards');
    } catch {
      failed = true;
    }
  });
  $effect(() => { if (session.me) goto(`${base}/`, { replaceState: true }); });

  const hero = $derived(boards?.find((b) => b.squares.length === 40) ?? null);

  // the move on the board: Bea rolls a 6 and lands on Ana's third square, with two casiñas
  const seats = [ANA, BEA, CRIS].map((p, i) => ({ ...p, id: i, engine_id: `p${i}`, is_me: i === 0 })) as unknown as Participant[];
  const OWNED: Record<string, [string, number]> = { s03: ['p0', 2], s04: ['p0', 2], s05: ['p0', 1], s12: ['p1', 0], s13: ['p1', 0], t01: ['p2', 0], s18: ['p2', 0], s01: ['p1', 5], s02: ['p1', 4] };
  const at = { p0: 24, p1: 6, p2: 33 };
  const play = {
    rules: { salary: 200 }, players: seats.map((p) => ({ id: p.engine_id, cash: 900 })),
    properties: Object.fromEntries(Object.entries(OWNED).map(([id, [owner, level]]) => [id, { owner, level, mortgaged: false }]))
  } as unknown as GameState;

  const TEXTS = { default: 'front.board_default', usc: 'front.board_usc' } as const;
</script>

<svelte:head><title>{APP_NAME}: {t('site.title')}</title></svelte:head>

{#snippet go()}
  <div class="go">
    <a class="btn" href="{base}/{door.open ? 'register' : 'join'}">{t(door.open ? 'auth.create_account' : 'auth.ask_access')}</a>
    <a class="btn secondary" href="{base}/login">{t('auth.login')}</a>
  </div>
  <a class="btn quiet small" href="{base}/login#code"><Icon name="ticket" />{t('front.have_code')}</a>
{/snippet}

<div class="front">
  <section class="hero" aria-labelledby="front-title">
    <div class="say">
      <h1 id="front-title">{t('front.title')}</h1>
      <p>{t('front.intro')}</p>
      {@render go()}
    </div>
    {#if !failed}
      <!-- a drawing: the squares are not to be pressed or read one by one -->
      <div class="show" inert aria-hidden="true">
        {#if hero}
          <Board board={hero} state={play} participants={seats} positions={at} activeId="p1" onselect={() => {}}>
            {#snippet center()}
              <div class="mid">
                <svg width="52" height="52"><use href="#i-logo" /></svg><b>{APP_NAME}</b>
                <Dice roll={[4, 2]} />
                <p>{t('front.play', { name: BEA.name, square: loc(hero.squares[6].short ?? hero.squares[6].name) })}</p>
              </div>
            {/snippet}
          </Board>
        {/if}
      </div>
    {/if}
  </section>

  <section aria-labelledby="front-how">
    <h2 id="front-how">{t('front.how')}</h2>
    <ol class="how">
      <li class="card">
        <span class="pic" aria-hidden="true">{#if boards?.[0]}<span class="pv"><BoardPreview squares={boards[0].squares} groups={boards[0].groups} emblem={boards[0].emblem} board={boards[0].id} /></span>{:else}<Icon name="dice" size="56px" />{/if}</span>
        <div><h3>{t('front.step1')}</h3><p>{t('front.step1_text')}</p></div>
      </li>
      <li class="card">
        <span class="pic four" aria-hidden="true">{#each [ANA, BEA, CRIS, DANI] as p (p.piece)}<Piece piece={p.piece} color={p.color} size={36} ring />{/each}</span>
        <div><h3>{t('front.step2')}</h3><p>{t('front.step2_text')}</p></div>
      </li>
      <li class="card">
        <span class="pic" aria-hidden="true"><span class="ding"><svg width="30" height="30"><use href="#i-logo" /></svg><span><b>{t('front.notice')}</b><small>{t('front.notice_text')}</small></span></span></span>
        <div><h3>{t('front.step3')}</h3><p>{t('front.step3_text')}</p></div>
      </li>
    </ol>
  </section>

  {#if boards?.length}
    <section aria-labelledby="front-boards">
      <h2 id="front-boards">{t('front.boards')}</h2>
      <ul class="boards">
        {#each boards as b (b.id)}
          <li class="card">
            <span class="pv"><BoardPreview squares={b.squares} groups={b.groups} emblem={b.emblem} board={b.id} /></span>
            <div><h3>{loc(b.name)}</h3>{#if b.id in TEXTS}<p>{t(TEXTS[b.id as keyof typeof TEXTS])}</p>{/if}<ToneBadge tone={b.tone} /></div>
          </li>
        {/each}
      </ul>
    </section>
  {/if}

  <section class="card last" aria-labelledby="front-last">
    <h2 id="front-last">{t('front.last')}</h2>
    {@render go()}
    <p class="small"><a href="{base}/help">{t('nav.help')}</a> · <a href="{base}/news">{t('news.title')}</a></p>
  </section>
</div>

<style>
  .front { max-width: 1112px; margin: 0 auto; padding: 16px; display: grid; grid-template-columns: minmax(0, 1fr); gap: 28px; }
  h1 { margin: 0; font-size: clamp(1.9rem, 1.2rem + 3vw, 3rem); line-height: 1.08; text-wrap: balance; }
  h2 { margin: 0 0 12px; }
  h3 { margin: 0; font-size: 1.05rem; }
  p { margin: 0; }
  .hero { display: grid; grid-template-columns: minmax(0, 1fr); gap: 20px; }
  .say { display: grid; gap: 14px; justify-items: start; font-size: 1.1rem; min-width: 0; }
  /* the place of the board is kept while it arrives, so nothing jumps */
  .show { width: 100%; aspect-ratio: 1; max-width: 560px; margin: 0 auto; }
  .go { display: flex; flex-wrap: wrap; gap: 10px; width: 100%; }
  .go .btn { flex: 1 1 130px; min-height: 54px; display: inline-flex; align-items: center; justify-content: center; font-size: 1.1rem; text-align: center; }
  .mid { height: 100%; display: grid; place-content: center; justify-items: center; gap: 6px; text-align: center; font-family: var(--f-display); font-size: 1.5rem; }
  .mid b { font-weight: var(--display-weight); }
  .mid p { font-family: var(--f-body, inherit); font-size: 1rem; line-height: 1.2; max-width: 13em; }
  ol, ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: minmax(0, 1fr); gap: 12px; }
  li.card { margin: 0; display: grid; gap: 14px; align-items: center; }
  .how li { grid-template-columns: 118px minmax(0, 1fr); }
  .pic { min-height: 84px; display: grid; place-items: center; }
  .pic .pv { width: 84px; }
  .pic.four { grid-template-columns: auto auto; gap: 6px; place-content: center; }
  .ding { display: flex; gap: 6px; align-items: center; padding: 7px; text-align: left; line-height: 1.15; font-size: 0.85rem; background: var(--surface-2); border: 1.5px solid var(--control); border-radius: min(var(--radius-sm), 6px); }
  .ding svg { flex: none; }
  .ding small { display: block; color: var(--muted); }
  .boards li { grid-template-columns: 112px minmax(0, 1fr); }
  .boards li > div { display: grid; gap: 6px; justify-items: start; }
  .last { display: grid; gap: 12px; justify-items: start; margin: 0; }
  .last h2 { margin: 0; }
  @media (max-width: 359px) {
    .how li { grid-template-columns: 92px minmax(0, 1fr); gap: 10px; }
    .ding svg { display: none; }
    .boards li { grid-template-columns: 84px minmax(0, 1fr); gap: 10px; }
  }
  @media (min-width: 900px) {
    .front { padding: 28px 16px; gap: 36px; }
    .hero { grid-template-columns: minmax(0, 1fr) minmax(0, 500px); gap: 40px; align-items: center; }
    .how { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    .how li { grid-template-columns: minmax(0, 1fr); align-content: start; text-align: center; }
    .pic { min-height: 100px; }
    .boards { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .last { justify-items: center; text-align: center; }
    .last .go { width: 420px; }
  }
</style>
