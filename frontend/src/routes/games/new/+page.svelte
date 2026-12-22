<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import BoardPreview from '$lib/components/BoardPreview.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import { errorMessage, loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { play } from '$lib/sound';
  import Piece from '$lib/components/Piece.svelte';
  import type { FriendRow, Overview } from '$lib/friends.svelte';
  import type { Game, Participant } from '$lib/types';

  type BoardOption = {
    id: string; name: Record<string, string>; default: boolean; size: number; price_min: number; price_max: number; emblem?: string | null;
    groups: { id: string; color: string; name: Record<string, string> }[];
    squares: { type: string; group: string | null; name: Record<string, string> }[];
  };
  let boards = $state<BoardOption[]>([]);
  let name = $state('');
  let boardId = $state('default');
  let timeout = $state(1440);
  let maxRounds = $state<number | null>(null);
  let cash = $state(1500);
  let auctions = $state(true);
  let offTurn = $state(true);
  let streetlights = $state(false);
  // with the streetlights on: only when broke (as always) or, once, whenever you like
  let lampsAnytime = $state(false);
  let divinePardon = $state(false);
  let isPublic = $state(false);
  // friends seated straight away (#26): at most the free seats of a new room
  const MAX_FRIENDS = 5;
  let friends = $state<FriendRow[]>([]);
  let picked = $state<number[]>([]);
  let error = $state<string | null>(null);
  let busy = $state(false);
  const TIMEOUTS = [60, 240, 720, 1440, 2880, 4320];
  const ROUNDS = [10, 15, 20, 30, 50];

  // «¡Revancha!» arrives with ?revancha=<game>: the form starts as that game was, and instead of
  // friends it offers the people who played it (all ticked; untick whoever should not come)
  const rematchOf = page.url.searchParams.get('revancha');
  let old = $state<Game | null>(null);
  let comers = $state<number[]>([]);
  const others = $derived((old?.participants ?? []).filter((p: Participant & { gone?: boolean }) => !p.is_me && !p.gone));
  // a value that is not among the usual ones (set through the API) is still offered, so it shows
  const timeouts = $derived(TIMEOUTS.includes(timeout) ? TIMEOUTS : [...TIMEOUTS, timeout].sort((a, b) => a - b));
  const roundsList = $derived(maxRounds == null || ROUNDS.includes(maxRounds) ? ROUNDS : [...ROUNDS, maxRounds].sort((a, b) => a - b));

  async function loadRematch(id: string) {
    try {
      const g = await api<Game>(`/games/${id}`);
      const s = g.settings as Game['settings'] & { rules: Record<string, unknown> };
      const r = s.rules;
      old = g;
      name = g.name.endsWith('(revancha)') ? g.name : `${g.name.slice(0, 48)} (revancha)`;
      if (boards.some((b) => b.id === g.board_id)) boardId = g.board_id;
      timeout = s.turn_timeout_minutes ?? 1440;
      cash = (r.starting_cash as number) ?? 1500;
      maxRounds = (r.max_rounds as number | null) ?? null;
      auctions = r.auction_mode !== 'off';
      offTurn = r.off_turn_management !== false;
      streetlights = !!r.streetlights;
      lampsAnytime = !!r.streetlights_anytime;
      divinePardon = !!r.divine_pardon;
      isPublic = !!g.public;
      comers = others.map((p) => p.id);
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
    }
  }

  onMount(async () => {
    api<Overview>('/friends').then((o) => (friends = o.friends)).catch(() => {});
    boards = await api<BoardOption[]>('/boards');
    // «Crear partida con este tablero» from «Tableros» arrives with ?board=
    const asked = page.url.searchParams.get('board');
    boardId = boards.find((b) => b.id === asked)?.id ?? boards.find((b) => b.default)?.id ?? boards[0]?.id ?? 'default';
    if (rematchOf) await loadRematch(rematchOf);
  });
  const streets = (b: BoardOption) => b.squares.filter((s) => s.group).map((s) => loc(s.name));

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    busy = true;
    error = null;
    const rules = {
      starting_cash: cash, max_rounds: maxRounds || null, auction_mode: auctions ? 'sealed' : 'off',
      off_turn_management: offTurn, manual_debts: offTurn, streetlights, streetlights_anytime: streetlights && lampsAnytime,
      divine_pardon: divinePardon
    };
    try {
      // a rematch keeps every other setting of the old game (salary, fines, houses…); a rule the old
      // game did not have yet is left out, so the server gives it the value of any new game
      const prev = (old?.settings ?? null) as (Record<string, unknown> & { rules: Record<string, unknown> }) | null;
      const g = await api<Game>(prev ? `/games/${rematchOf}/rematch` : '/games', {
        method: 'POST',
        body: prev
          ? { name, board_id: boardId, public: isPublic, invite: comers,
              settings: { ...prev, turn_timeout_minutes: timeout, rules: { ...prev.rules, ...rules } } }
          : { name, board_id: boardId, public: isPublic, friends: picked, settings: { turn_timeout_minutes: timeout, rules } }
      });
      goto(`${base}/games/${g.id}`);
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
    } finally {
      busy = false;
    }
  }
  const label = (m: number) => (m < 1440 ? t('new.hours', { n: m / 60 }) : t('new.days', { n: m / 1440 }));

  // «Ritmo»: three presets for the time per turn and the rounds; «by hand» keeps every value
  const PACES = [
    { id: 'fast', timeout: 60, rounds: 20 },
    { id: 'normal', timeout: 1440, rounds: null },
    { id: 'calm', timeout: 2880, rounds: null }
  ] as const;
  const pace = $derived(PACES.find((p) => p.timeout === timeout && p.rounds === maxRounds)?.id ?? null);
  function choosePace(id: string) {
    const p = PACES.find((x) => x.id === id);
    if (p) { timeout = p.timeout; maxRounds = p.rounds; }
  }
  const paceHelp = (p: (typeof PACES)[number]) => t('new.pace_help', { time: label(p.timeout), rounds: p.rounds });
  // on a computer the values by hand are in sight; on a phone they fold away
  let byHand = $state(typeof window !== 'undefined' && window.matchMedia('(min-width: 1000px)').matches);

  const chosenBoard = $derived(boards.find((b) => b.id === boardId));
  const ruleNames = $derived([
    auctions && t('new.auctions_short'), offTurn && t('new.off_turn_short'),
    streetlights && (lampsAnytime ? t('new.streetlights_anytime_short') : t('new.streetlights')), divinePardon && t('new.divine_pardon')
  ].filter(Boolean) as string[]);
  const invited = $derived(old ? others.filter((p) => comers.includes(p.id)).map((p) => p.name)
    : friends.filter((f) => picked.includes(f.id)).map((f) => f.name));
  /** «Así queda»: what was chosen, in a few lines */
  const summary = $derived([
    chosenBoard ? t('new.sum_board', { board: loc(chosenBoard.name), cash }) : '',
    t('new.sum_pace', { time: label(timeout), rounds: maxRounds }),
    ruleNames.length ? t('new.sum_rules', { list: ruleNames.join(', ') }) : t('new.sum_no_rules'),
    (isPublic ? t('new.who_anyone') : t('new.who_link')) + (invited.length ? ' · ' + t('new.sum_invites', { names: invited.join(', ') }) : '')
  ].filter(Boolean));
</script>

<div class="container np-page">
  <h1>{old ? t('new.rematch_title') : t('new.title')}</h1>
  {#if old}<p class="muted lead">{t('new.rematch_lead', { name: old.name })}</p>{/if}
  <form class="np" onsubmit={submit}>
    <div class="col main">
      <div class="card stack table">
        <ErrorBox message={error} />
        <label>{t('new.name')}<input required maxlength="60" placeholder={t('new.name_placeholder')} bind:value={name} /></label>
        <fieldset class="boards">
          <legend>{t('new.board')}</legend>
          <div class="board-row">
            {#each boards as b (b.id)}
              <label class="board-option" class:on={boardId === b.id}>
                <input type="radio" name="board" value={b.id} bind:group={boardId} />
                <span class="preview"><BoardPreview squares={b.squares} groups={b.groups} emblem={b.emblem} /></span>
                <span class="info">
                  <strong>{loc(b.name)}</strong>
                  <span class="muted small">{t('new.board_info', { n: b.size, min: b.price_min, max: b.price_max })}</span>
                  <span class="muted small sample">{streets(b).slice(0, 4).join(' · ')}…</span>
                </span>
                {#if boardId === b.id}<span class="picked" aria-hidden="true"><Icon name="check" size="1.1em" /></span>{/if}
              </label>
            {/each}
          </div>
          {#if chosenBoard}
            <a class="see small" href="{base}/boards/{boardId}">{t('boards.see_named', { name: loc(chosenBoard.name) })}</a>
          {/if}
        </fieldset>
      </div>

      <div class="card rules">
        <fieldset>
        <legend><h2>{t('new.house_rules')}</h2></legend>
        <div class="tiles">
          <label class="tile" class:on={auctions}><input type="checkbox" role="switch" bind:checked={auctions} />
            <span class="sw" aria-hidden="true"></span>
            <span class="txt"><strong>{t('new.auctions_short')}</strong><span class="small muted">{t('new.auctions_help')}</span></span></label>
          <label class="tile" class:on={offTurn}><input type="checkbox" role="switch" bind:checked={offTurn} />
            <span class="sw" aria-hidden="true"></span>
            <span class="txt"><strong>{t('new.off_turn_short')}</strong><span class="small muted">{t('new.off_turn_help')}</span></span></label>
          <label class="tile" class:on={streetlights}><input type="checkbox" role="switch" bind:checked={streetlights} onchange={() => streetlights && play('night')} />
            <span class="sw" aria-hidden="true"></span>
            <span class="txt"><strong><span class="rule-ico night" class:on={streetlights}><Icon name="night" /></span> {t('new.streetlights')}</strong><span class="small muted">{t('new.streetlights_help')}</span></span></label>
          <label class="tile" class:on={divinePardon}><input type="checkbox" role="switch" bind:checked={divinePardon} onchange={() => divinePardon && play('pray')} />
            <span class="sw" aria-hidden="true"></span>
            <span class="txt"><strong><span class="rule-ico pray" class:on={divinePardon}><Icon name="pray" /></span> {t('new.divine_pardon')}</strong><span class="small muted">{t('new.divine_pardon_help')}</span></span></label>
        </div>
        {#if streetlights}
          <fieldset class="when">
            <legend><Icon name="night" /> {t('new.streetlights_when')}</legend>
            <div class="seg two">
              <label class:on={!lampsAnytime}><input type="radio" name="lamps-when" value={false} bind:group={lampsAnytime} />
                <strong>{t('new.streetlights_broke')}</strong></label>
              <label class:on={lampsAnytime}><input type="radio" name="lamps-when" value={true} bind:group={lampsAnytime} />
                <strong>{t('new.streetlights_anytime')}</strong></label>
            </div>
            <p class="small muted">{t(lampsAnytime ? 'new.streetlights_anytime_help' : 'new.streetlights_broke_help')}</p>
          </fieldset>
        {/if}
        </fieldset>
      </div>

      <div class="card stack whobox">
        <fieldset class="who">
          <legend><h2>{t('new.who')}</h2></legend>
          <div class="who-row">
            <label class="opt" class:on={!isPublic}><input type="radio" name="who" value={false} bind:group={isPublic} />
              <span><strong>{t('new.who_link')}</strong><span class="small muted block">{t('new.who_link_help')}</span></span></label>
            <label class="opt" class:on={isPublic}><input type="radio" name="who" value={true} bind:group={isPublic} />
              <span><strong>{t('new.who_anyone')}</strong><span class="small muted block">{t('new.who_anyone_help')}</span></span></label>
          </div>
        </fieldset>
        {#if old}
          <fieldset class="friends rematch">
            <legend>{t('new.rematch_with')} <span class="muted small">{t('friends.room_count', { n: comers.length, max: others.length })}</span></legend>
            {#if others.length}
              <div class="chips">
                {#each others as p (p.id)}
                  {@const on = comers.includes(p.id)}
                  <label class="chip" class:on>
                    <input type="checkbox" value={p.id} bind:group={comers} />
                    <span aria-hidden="true" class="token"><Piece piece={p.piece} color={p.color} size={28} /></span>
                    <span class="names"><strong>{p.name}</strong>{#if p.username}<span class="small muted">@{p.username}</span>{/if}</span>
                    {#if on}<span class="tick" aria-hidden="true"><Icon name="check" size="1em" /></span>{/if}
                  </label>
                {/each}
              </div>
              <p class="small muted">{t('new.rematch_help')}</p>
            {:else}
              <p class="small muted">{t('new.rematch_nobody')}</p>
            {/if}
          </fieldset>
        {:else if friends.length}
          <fieldset class="friends">
            <legend>{t('friends.room_legend')} <span class="muted small">{t('friends.room_count', { n: picked.length, max: MAX_FRIENDS })}</span></legend>
            <div class="chips">
              {#each friends as f (f.id)}
                {@const on = picked.includes(f.id)}
                <label class="chip" class:on class:off={!on && picked.length >= MAX_FRIENDS}>
                  <input type="checkbox" value={f.id} bind:group={picked} disabled={!on && picked.length >= MAX_FRIENDS} />
                  <span aria-hidden="true" class="token"><Piece piece={f.piece} color={f.color} size={28} /></span>
                  <span class="names"><strong>{f.name}</strong>{#if f.username}<span class="small muted">@{f.username}</span>{/if}</span>
                  {#if on}<span class="tick" aria-hidden="true"><Icon name="check" size="1em" /></span>{/if}
                </label>
              {/each}
            </div>
            <p class="small muted">{t('friends.room_help')}</p>
          </fieldset>
        {/if}
      </div>
    </div>

    <div class="col side">
      <div class="card stack pace">
        <fieldset class="paces">
          <legend><h2>{t('new.pace')}</h2></legend>
          <div class="seg">
            {#each PACES as p (p.id)}
              <label class:on={pace === p.id}><input type="radio" name="pace" checked={pace === p.id} onchange={() => choosePace(p.id)} />
                <strong>{t(`new.pace.${p.id}`)}</strong><span class="small">{paceHelp(p)}</span></label>
            {/each}
          </div>
        </fieldset>
        <details bind:open={byHand}>
          <summary>{t('new.by_hand')} <span class="muted small">{t('new.by_hand_hint')}</span></summary>
          <div class="hand">
            <label>{t('new.timeout')}<select bind:value={timeout}>{#each timeouts as m}<option value={m}>{label(m)}</option>{/each}</select></label>
            <label>{t('new.starting_cash')}<input type="number" min="500" max="10000" step="100" bind:value={cash} /></label>
            <label>{t('new.max_rounds')}
              <select bind:value={maxRounds}>
                <option value={null}>{t('new.no_limit')}</option>
                {#each roundsList as n}<option value={n}>{n}</option>{/each}
              </select>
            </label>
          </div>
          <p class="muted small">{t('new.max_rounds_hint')}</p>
        </details>
      </div>

      <section class="card sum" aria-labelledby="sum-title">
        <h2 id="sum-title">{t('new.summary')}</h2>
        <ul class="small">{#each summary as line}<li>{line}</li>{/each}</ul>
        <p class="small muted line">{summary.join(' · ')}</p>
        <button type="submit" class="big" disabled={busy}>{old ? t('new.rematch_create') : t('new.create')}</button>
      </section>
    </div>
  </form>
</div>

<style>
  .np-page h1 { margin-bottom: 12px; }
  .np-page .lead { margin: -6px 0 14px; max-width: 70ch; }
  .np { display: flex; flex-direction: column; gap: 14px; }
  .col { display: contents; }
  /* phone order: the table, the pace, the rules, who, and «Así queda» stuck at the bottom */
  .table { order: 1; } .pace { order: 2; } .rules { order: 3; } .whobox { order: 4; } .sum { order: 5; }
  fieldset { border: none; padding: 0; margin: 0; min-width: 0; }
  legend { padding: 0; font-weight: 700; font-size: 0.9rem; margin-bottom: 6px; }
  legend h2 { font-size: 1.15rem; margin: 0; }
  .block { display: block; font-weight: 400; margin-top: 2px; }

  .boards { display: grid; gap: 8px; }
  .board-row { display: flex; gap: 10px; overflow-x: auto; scroll-snap-type: x mandatory; padding: 2px 2px 6px; margin: 0 -2px; }
  .board-option {
    position: relative; flex: 0 0 min(82%, 300px); scroll-snap-align: start;
    display: grid; grid-template-columns: 64px 1fr; gap: 10px; align-items: center; padding: 10px;
    border: 1.5px solid var(--control); border-radius: var(--radius-sm); cursor: pointer; font-weight: 400; background: var(--surface);
  }
  .board-option.on { border-color: var(--focus); box-shadow: 0 0 0 2px var(--focus); }
  .board-option:has(input:focus-visible) { outline: 3px solid var(--focus); outline-offset: 2px; }
  .board-option input, .chip input, .tile input, .seg input { position: absolute; opacity: 0; width: 1px; height: 1px; }
  .picked { position: absolute; top: 6px; right: 8px; color: var(--focus); }
  .info { display: grid; gap: 2px; min-width: 0; }
  .sample { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .see { justify-self: start; padding: 4px 0; }

  .tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(220px, 100%), 1fr)); gap: 10px; }
  .tile {
    position: relative; display: grid; grid-template-columns: auto 1fr; gap: 10px; align-items: start; padding: 10px 12px;
    border: 1.5px solid var(--control); border-radius: var(--radius-sm); background: var(--surface); cursor: pointer; font-weight: 400;
  }
  .tile.on { border: 2px solid var(--board-line); background: var(--surface-2); }
  .tile:has(input:focus-visible), .chip:has(input:focus-visible), .seg label:has(input:focus-visible), .opt:has(input:focus-visible) { outline: 3px solid var(--focus); outline-offset: 2px; }
  .sw { width: 42px; height: 24px; border-radius: 12px; border: 2px solid var(--board-line); background: var(--surface); position: relative; margin-top: 2px; }
  .sw::after { content: ''; position: absolute; top: 2px; left: 2px; width: 16px; height: 16px; border-radius: 50%; background: var(--board-line); transition: left 0.15s; }
  .tile.on .sw { background: var(--good); }
  .tile.on .sw::after { left: 20px; background: var(--good-ink, #fff); }
  .txt { display: grid; gap: 2px; min-width: 0; }
  .txt strong { display: inline-flex; align-items: center; gap: 6px; }

  .who-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(200px, 100%), 1fr)); gap: 8px; }
  .opt { display: flex; gap: 10px; align-items: flex-start; padding: 10px; border: 1.5px solid var(--control); border-radius: var(--radius-sm); font-weight: 400; cursor: pointer; }
  .opt.on { border-color: var(--focus); box-shadow: 0 0 0 2px var(--focus); }
  .opt input { margin-top: 3px; }
  .friends { display: grid; gap: 6px; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; }
  .chip {
    position: relative; display: inline-flex; align-items: center; gap: 8px; min-height: 44px; padding: 4px 12px 4px 4px;
    border: 1.5px solid var(--control); border-radius: 999px; background: var(--surface); cursor: pointer; font-weight: 400; max-width: 100%;
  }
  .chip.on { border: 2px solid var(--board-line); background: var(--surface-2); }
  .chip.off { opacity: 0.6; cursor: not-allowed; }
  .chip .token { display: inline-flex; flex: none; }
  .chip .names { display: grid; min-width: 0; line-height: 1.15; }
  .chip .names > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .tick { color: var(--good); display: inline-flex; }

  .seg { display: grid; grid-template-columns: repeat(3, 1fr); border: 2px solid var(--board-line); border-radius: var(--radius-sm); overflow: hidden; }
  .seg label { position: relative; display: grid; justify-items: center; text-align: center; gap: 0; padding: 8px 4px; min-height: 48px; cursor: pointer; font-weight: 400; background: var(--surface); }
  .seg label + label { border-left: 2px solid var(--board-line); }
  .seg label.on { background: var(--accent); color: var(--accent-ink); }
  .seg label .small { line-height: 1.2; }
  .seg.two { grid-template-columns: 1fr 1fr; }
  .when { margin-top: 12px; display: grid; gap: 6px; }
  .when legend { display: inline-flex; align-items: center; gap: 6px; font-weight: 700; margin-bottom: 6px; }
  .when p { margin: 0; }
  details summary { cursor: pointer; font-weight: 700; min-height: 44px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; list-style: none; }
  details summary::-webkit-details-marker { display: none; }
  details summary::before { content: ''; border: 6px solid transparent; border-left: 8px solid currentColor; margin-right: -2px; transition: transform 0.15s; transform-origin: 4px 6px; }
  details[open] summary::before { transform: rotate(90deg); }
  .hand { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; }
  .hand label { font-weight: 700; font-size: 0.9rem; }

  .sum { position: sticky; bottom: calc(8px + env(safe-area-inset-bottom)); z-index: 2; padding: 10px 14px; }
  .sum h2, .sum ul { display: none; }
  .sum .line { margin: 0 0 8px; display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  /* phones: the rules and who in two columns, titles only (the summary says the rest) */
  @media (max-width: 599px) {
    .tiles, .who-row { grid-template-columns: 1fr 1fr; }
    .tile { grid-template-columns: 1fr; justify-items: start; gap: 6px; }
    .tile .txt .small, .opt .block { display: none; }
    .opt { align-items: center; min-height: 48px; }
  }
  .sum ul { margin: 6px 0 12px; padding-left: 20px; }
  .big { width: 100%; min-height: 52px; font-size: 1.1rem; }

  @media (min-width: 1000px) {
    .np { display: grid; grid-template-columns: 1.35fr 1fr; gap: 20px; align-items: start; }
    .col { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
    .col.side { position: sticky; top: calc(var(--top-chrome, 60px) + 16px); }
    .board-row { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); overflow: visible; }
    .sum { position: static; padding: 16px; }
    .sum h2 { display: block; }
    .sum ul { display: block; }
    .sum .line { display: none; }
  }
</style>
