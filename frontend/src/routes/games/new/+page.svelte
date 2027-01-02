<script lang="ts">
  import { APP_NAME } from '$lib/brand';
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import BackLink from '$lib/components/BackLink.svelte';
  import { api, ApiError } from '$lib/api';
  import BoardPreview from '$lib/components/BoardPreview.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import { errorMessage, loc, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { play } from '$lib/sound';
  import BotBadge from '$lib/components/BotBadge.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import type { FriendRow, Overview } from '$lib/friends.svelte';
  import ToneBadge from '$lib/components/ToneBadge.svelte';
  import { ui } from '$lib/theme.svelte';
  import { toneOf } from '$lib/tone';
  import type { Game, Participant, Tone } from '$lib/types';

  type BoardOption = {
    id: string; name: Record<string, string>; default: boolean; size: number; price_min: number; price_max: number; emblem?: string | null; tone?: Tone | null;
    groups: { id: string; color: string; name: Record<string, string> }[];
    squares: { type: string; group: string | null; name: Record<string, string> }[];
    /** the jails to choose from (#294): the board's own first, with no id; some boards have only that one */
    jails: { id: string | null; name: Record<string, string>; help: Record<string, string> | null; tone?: Tone | null; corners: { icon: string | null; short: Record<string, string> }[] }[];
    /** what comes ticked with this board (#445) */
    starts: { jail: string | null; divine_pardon: boolean; streetlights: boolean };
  };
  let all = $state<BoardOption[]>([]);
  // «Ocultar lo +18» (#23), unless you come from that board or from a game on it
  let keep = $state<string | null>(null);
  const boards = $derived(all.filter((b) => !ui.hide_adult || b.tone !== 'adult' || b.id === keep));
  let name = $state('');
  let boardId = $state('default');
  let timeout = $state(1440);
  let maxRounds = $state<number | null>(null);
  let cash = $state(1500);
  // the streetlights, the pardon and the jail come as each board has them (#445), until you touch them:
  // from then on, what you chose stays, whatever board you change to. In a rematch, the old game's
  let lampsPick = $state<boolean | null>(null);
  let pardonPick = $state<boolean | null>(null);
  // with the streetlights on: only when broke (as always) or, once, whenever you like
  let lampsAnytime = $state(false);
  let gifts = $state(false);
  // the jail (#294): what it is called and looks like; null is the board's own, undefined the one it starts with
  let jailPick = $state<string | null | undefined>(undefined);
  let isPublic = $state(false);
  // friends seated straight away (#26): at most the free seats of a new room
  const MAX_FRIENDS = 5;
  let friends = $state<FriendRow[]>([]);
  let picked = $state<number[]>([]);
  // bots (#250) that sit down with the room already made; in a rematch, besides the ones of before
  let bots = $state(0);
  let error = $state<string | null>(null);
  let busy = $state(false);
  const TIMEOUTS = [15, 30, 60, 240, 720, 1440, 2880, 4320];
  const ROUNDS = [10, 15, 20, 30, 40, 50];

  // «¡Revancha!» arrives with ?revancha=<game>: the form starts as that game was, and instead of
  // friends it offers the people who played it (all ticked; untick whoever should not come)
  const rematchOf = page.url.searchParams.get('revancha');
  let old = $state<Game | null>(null);
  let comers = $state<number[]>([]);
  const others = $derived((old?.participants ?? []).filter((p: Participant & { gone?: boolean }) => !p.is_me && !p.gone));
  // «Invitar» is the same block in both: in a rematch the players of before come first, then the
  // friends who were not in that game (the API marks which players are friends already)
  const playedFriends = $derived(new Set(others.map((p) => p.friend_id).filter((id): id is number => id != null)));
  const pool = $derived(old ? friends.filter((f) => !playedFriends.has(f.id)) : friends);
  const inviting = $derived((old ? comers.length : 0) + picked.length + bots);
  const full = $derived(inviting >= MAX_FRIENDS);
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
      if (all.some((b) => b.id === g.board_id)) boardId = keep = g.board_id;
      timeout = s.turn_timeout_minutes ?? 1440;
      cash = (r.starting_cash as number) ?? 1500;
      maxRounds = (r.max_rounds as number | null) ?? null;
      lampsPick = !!r.streetlights;
      lampsAnytime = !!r.streetlights_anytime;
      pardonPick = !!r.divine_pardon;
      gifts = r.two_sided_trades === false;
      jailPick = (s as { jail?: string | null }).jail ?? null;
      isPublic = !!g.public;
      comers = others.map((p) => p.id);
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
    }
  }

  onMount(async () => {
    api<Overview>('/friends').then((o) => {
      friends = o.friends;
      // «Retar a una partida» from a friend's profile arrives with ?friend=
      const rival = Number(page.url.searchParams.get('friend'));
      if (friends.some((f) => f.id === rival) && !picked.includes(rival)) picked = [...picked, rival];
    }).catch(() => {});
    all = await api<BoardOption[]>('/boards');
    // «Crear partida con este tablero» from a board arrives with ?board=
    const asked = page.url.searchParams.get('board');
    keep = asked;
    boardId = boards.find((b) => b.id === asked)?.id ?? boards.find((b) => b.default)?.id ?? boards[0]?.id ?? 'default';
    if (rematchOf) await loadRematch(rematchOf);
  });
  const streets = (b: BoardOption) => b.squares.filter((s) => s.group).map((s) => loc(s.name));

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    busy = true;
    error = null;
    const rules = {
      starting_cash: cash, max_rounds: maxRounds || null,
      // auctions and playing off turn are part of every game, not a house rule
      auction_mode: 'sealed', off_turn_management: true, manual_debts: true, streetlights, streetlights_anytime: streetlights && lampsAnytime,
      divine_pardon: divinePardon,
      two_sided_trades: !gifts
    };
    try {
      // a rematch keeps every other setting of the old game (salary, fines, houses…); a rule the old
      // game did not have yet is left out, so the server gives it the value of any new game
      const prev = (old?.settings ?? null) as (Record<string, unknown> & { rules: Record<string, unknown> }) | null;
      const g = await api<Game>(prev ? `/games/${rematchOf}/rematch` : '/games', {
        method: 'POST',
        body: prev
          ? { name, board_id: boardId, public: isPublic, invite: comers, friends: picked, bots,
              // at another pace, how long an auction waits is the new pace's
              settings: { ...prev, ...(prev.turn_timeout_minutes === timeout ? {} : { auction_hours: undefined }), turn_timeout_minutes: timeout, jail: jail?.id ?? null, rules: { ...prev.rules, ...rules } } }
          : { name, board_id: boardId, public: isPublic, friends: picked, bots, settings: { turn_timeout_minutes: timeout, jail: jail?.id ?? null, rules } }
      });
      goto(`${base}/games/${g.id}`);
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
    } finally {
      busy = false;
    }
  }
  const label = (m: number) => (m < 60 ? t('new.minutes', { n: m }) : m < 1440 ? t('new.hours', { n: m / 60 }) : t('new.days', { n: m / 1440 }));

  // «Ritmo»: four presets for the time per turn and the rounds; «by hand» keeps every value
  const PACES = [
    { id: 'faster', timeout: 15, rounds: 40 },
    { id: 'fast', timeout: 60, rounds: null },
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
  // one this board does not have gives way to the board's own, and comes back with the board
  const jailOf = (b: BoardOption) => b.jails.find((j) => j.id === (jailPick === undefined ? b.starts.jail : jailPick)) ?? b.jails[0];
  const lampsOf = (b: BoardOption) => lampsPick ?? b.starts.streetlights;
  const jail = $derived(chosenBoard && jailOf(chosenBoard));
  const streetlights = $derived(!!chosenBoard && lampsOf(chosenBoard));
  const divinePardon = $derived(pardonPick ?? !!chosenBoard?.starts.divine_pardon);
  /** the one it starts with goes first */
  const jails = $derived(chosenBoard ? [...chosenBoard.jails].sort((a, b) => Number(b.id === chosenBoard.starts.jail) - Number(a.id === chosenBoard.starts.jail)) : []);
  const tone = $derived(chosenBoard ? toneOf(chosenBoard, jail, streetlights) : null);
  const toneWhy = $derived(tone?.why === 'jail' && jail ? loc(jail.name) : tone?.why === 'streetlights' ? t('new.streetlights') : null);
  const ruleNames = $derived([
    streetlights ? (lampsAnytime ? t('new.streetlights_anytime_short') : t('new.streetlights')) : '',
    divinePardon ? t('new.divine_pardon') : '',
    gifts ? t('new.gifts') : ''
  ].filter(Boolean));
  const invited = $derived([
    ...(old ? others.filter((p) => !p.is_bot && comers.includes(p.id)).map((p) => p.name) : []),
    ...pool.filter((f) => picked.includes(f.id)).map((f) => f.name)
  ]);
  const botsIn = $derived(bots + others.filter((p) => p.is_bot && comers.includes(p.id)).length);
  /** «Así queda»: what was chosen, in a few lines */
  const summary = $derived([
    chosenBoard ? t('new.sum_board', { board: loc(chosenBoard.name), cash }) : '',
    t('new.sum_pace', { time: label(timeout), rounds: maxRounds }),
    ruleNames.length ? t('new.sum_rules', { list: ruleNames.join(', ') }) : t('new.sum_no_rules'),
    jail && jails.length > 1 ? t('new.sum_jail', { name: loc(jail.name) }) : '',
    (isPublic ? t('new.who_anyone') : t('new.who_link')) + (invited.length ? ' · ' + t('new.sum_invites', { names: invited.join(', ') }) : '') + (botsIn ? ' · ' + t('new.sum_bots', { n: botsIn }) : '')
  ].filter(Boolean));
</script>

<svelte:head><title>{old ? t('new.rematch_title') : t('new.title')} · {APP_NAME}</title></svelte:head>

<div class="container np-page">
  <BackLink />
  <h1>{old ? t('new.rematch_title') : t('new.title')}</h1>
  <p class="muted lead">{old ? t('new.rematch_lead', { name: old.name }) : t('new.lead')}</p>
  <form class="np" onsubmit={submit}>
    <div class="col main">
      <div class="card stack table">
        <ErrorBox message={error} />
        <label>{t('new.name')}<input required maxlength="60" placeholder={t('new.name_placeholder')} bind:value={name} /></label>
        <fieldset class="boards">
          <legend>{t('new.board')}</legend>
          <div class="board-row">
            {#each boards as b (b.id)}
              <label class="board-option choice" class:on={boardId === b.id}>
                <input type="radio" name="board" value={b.id} bind:group={boardId} />
                <span class="preview"><BoardPreview squares={b.squares} groups={b.groups} emblem={b.emblem} board={b.id} /></span>
                <span class="info">
                  <strong>{loc(b.name)}</strong>
                  {#if b.tone}<ToneBadge tone={toneOf(b, jailOf(b), lampsOf(b)).tone ?? b.tone} />{/if}
                  <span class="muted small">{t('new.board_info', { n: b.size, min: b.price_min, max: b.price_max })}</span>
                  <span class="muted small sample">{streets(b).slice(0, 4).join(' · ')}…</span>
                </span>
              </label>
            {/each}
          </div>
          {#if chosenBoard}
            <a class="btn secondary see" href="{base}/boards/{boardId}"><Icon name="board" />{t('boards.see_named', { name: loc(chosenBoard.name) })}</a>
          {/if}
        </fieldset>
      </div>

      <div class="card rules">
        <fieldset>
        <legend><h2>{t('new.house_rules')}</h2></legend>
        <div class="rule-list">
          <div class="rule-wrap">
            <label class="check rule"><input type="checkbox" checked={streetlights} aria-describedby="streetlights-help" onchange={(e) => { if ((lampsPick = e.currentTarget.checked)) play('night'); }} />
              <span><strong><span class="rule-ico night" class:on={streetlights}><Icon name="night" /></span> {t('new.streetlights')}</strong><span class="small muted block" id="streetlights-help">{t('new.streetlights_help')}</span></span></label>
            {#if streetlights}
              <label class="check rule sub-rule"><input type="checkbox" bind:checked={lampsAnytime} aria-describedby="lamps-help" />
                <span><strong>{t('new.streetlights_anytime_check')}</strong><span class="small muted block" id="lamps-help">{t('new.streetlights_anytime_help')}</span></span></label>
            {/if}
          </div>
          <label class="check rule"><input type="checkbox" checked={divinePardon} aria-describedby="pardon-help" onchange={(e) => { if ((pardonPick = e.currentTarget.checked)) play('pray'); }} />
            <span><strong><span class="rule-ico pray" class:on={divinePardon}><Icon name="pray" /></span> {t('new.divine_pardon')}</strong><span class="small muted block" id="pardon-help">{t('new.divine_pardon_help')}</span></span></label>
          <label class="check rule"><input type="checkbox" bind:checked={gifts} aria-describedby="gifts-help" />
            <span><strong><span class="rule-ico"><Icon name="swap" /></span> {t('new.gifts')}</strong><span class="small muted block" id="gifts-help">{t('new.gifts_help')}</span></span></label>
        </div>
        </fieldset>
        {#if jails.length > 1}
          <fieldset class="jails" aria-describedby="jail-help">
            <legend>{t('new.jail')}</legend>
            <p class="small muted" id="jail-help">{t('new.jail_help')}</p>
            <div class="jail-row">
              {#each jails as j (j.id)}
                <label class="jail choice" class:on={jail?.id === j.id}><input type="radio" name="jail" checked={jail?.id === j.id} onchange={() => (jailPick = j.id)} />
                  <Icon name={j.corners[0].icon ?? 'lamp'} size="28px" />
                  <span><strong>{loc(j.name)}</strong><span class="small muted block">{j.help ? loc(j.help) : t(j.tone === 'spicy' ? 'new.jail_spicy' : 'new.jail_own')}</span></span></label>
              {/each}
            </div>
            {#if jail}
              <div class="corners"><span class="small muted">{t('new.jail_corners')}</span>
                {#each jail.corners as c}<span class="corner"><Icon name={c.icon ?? 'lamp'} size="26px" /><b>{loc(c.short)}</b></span>{/each}</div>
            {/if}
          </fieldset>
        {/if}
      </div>

      <div class="card stack whobox">
        <fieldset class="who">
          <legend><h2>{t('new.who')}</h2></legend>
          <div class="who-row">
            <label class="opt choice" class:on={!isPublic}><input type="radio" name="who" value={false} bind:group={isPublic} />
              <span><strong>{t('new.who_link')}</strong><span class="small muted block">{t('new.who_link_help')}</span></span></label>
            <label class="opt choice" class:on={isPublic}><input type="radio" name="who" value={true} bind:group={isPublic} />
              <span><strong>{t('new.who_anyone')}</strong><span class="small muted block">{t('new.who_anyone_help')}</span></span></label>
          </div>
        </fieldset>
        {#if old || friends.length}
          <fieldset class="friends">
            <legend>{t('new.invite')} <span class="muted small">{t('friends.room_count', { n: inviting, max: MAX_FRIENDS })}</span></legend>
            {#if old && others.length}
              <p class="sub small muted" id="inv-played">{t('new.invite_played')}</p>
              <div class="chips" role="group" aria-labelledby="inv-played">
                {#each others as p (p.id)}
                  {@const on = comers.includes(p.id)}
                  <label class="chip choice" class:on class:off={!on && full}>
                    <input type="checkbox" value={p.id} bind:group={comers} disabled={!on && full} />
                    <span aria-hidden="true" class="token"><Piece piece={p.piece} color={p.color} size={28} /></span>
                    <span class="names"><strong>{p.name}</strong>{#if p.is_bot}<BotBadge />{:else if p.username}<span class="small muted">@{p.username}</span>{/if}</span>
                  </label>
                {/each}
              </div>
            {/if}
            {#if pool.length}
              {#if old}<p class="sub small muted" id="inv-more">{t('new.invite_more')}</p>{/if}
              <div class="chips" role={old ? 'group' : undefined} aria-labelledby={old ? 'inv-more' : undefined}>
                {#each pool as f (f.id)}
                  {@const on = picked.includes(f.id)}
                  <label class="chip choice" class:on class:off={!on && full}>
                    <input type="checkbox" value={f.id} bind:group={picked} disabled={!on && full} />
                    <span aria-hidden="true" class="token"><Piece piece={f.piece} color={f.color} size={28} /></span>
                    <span class="names"><strong>{f.name}</strong>{#if f.username}<span class="small muted">@{f.username}</span>{/if}</span>
                  </label>
                {/each}
              </div>
            {/if}
            {#if !others.length || pool.length || others.some((p) => !p.is_bot)}<p class="small muted">{t(old && !others.length && !pool.length ? 'new.rematch_nobody' : 'friends.room_help')}</p>{/if}
          </fieldset>
        {/if}
        <div class="bots" role="group" aria-labelledby="bots-title" aria-describedby="bots-help">
          <span class="what"><strong id="bots-title"><Icon name="bot" /> {t(old && others.some((p) => p.is_bot) ? 'new.bots_more' : 'new.bots')}</strong><span class="small muted block" id="bots-help">{t('new.bots_help')}</span></span>
          <span class="count-bots">
            <button type="button" class="secondary step" aria-label={t('new.bots_less')} disabled={!bots} onclick={() => (bots -= 1)}>−</button>
            <output aria-live="polite">{bots}</output>
            <button type="button" class="secondary step" aria-label={t('new.bots_add')} disabled={full} onclick={() => (bots += 1)}>+</button>
          </span>
        </div>
      </div>
    </div>

    <div class="col side">
      <div class="card stack pace">
        <fieldset class="paces">
          <legend><h2>{t('new.pace')}</h2></legend>
          <div class="seg">
            {#each PACES as p (p.id)}
              <label class="choice" class:on={pace === p.id}><input type="radio" name="pace" checked={pace === p.id} onchange={() => choosePace(p.id)} />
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

      <section class="card sum" data-dock aria-labelledby="sum-title">
        <h2 id="sum-title">{t('new.summary')}</h2>
        {#if tone?.tone}<p class="tone-line" aria-live="polite"><ToneBadge tone={tone.tone} />{#if toneWhy}<span class="muted small">{t('tone.why', { name: toneWhy })}</span>{/if}</p>{/if}
        <ul class="small">{#each summary as line}<li>{line}</li>{/each}</ul>
        <p class="small muted line">{summary.join(' · ')}</p>
        <button type="submit" class="big" disabled={busy}>{old ? t('new.rematch_create') : t('new.create')}</button>
      </section>
    </div>
  </form>
</div>

<style>
  .boards { margin-top: 12px; }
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
  .board-row { display: flex; gap: 10px; overflow-x: auto; scroll-snap-type: x mandatory; padding: 10px 8px 6px 2px; margin: -8px -2px 0; }
  .board-option {
    position: relative; flex: 0 0 min(82%, 300px); scroll-snap-align: start;
    display: grid; grid-template-columns: 64px 1fr; gap: 10px; align-items: center; padding: 10px; cursor: pointer;
  }
  .info { display: grid; gap: 2px; min-width: 0; }
  .sample { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .see { justify-self: start; text-align: left; }

  .rule-list { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(260px, 100%), 1fr)); gap: 12px 20px; }
  .rule { gap: 10px; }
  .rule input { width: 22px; height: 22px; margin: 2px 0 0; flex: none; }
  .rule-wrap { display: grid; gap: 10px; align-content: start; }
  .jails { margin-top: 18px; display: grid; gap: 10px; }
  .jails p { margin: -4px 0 0; }
  .jail-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(180px, 100%), 1fr)); gap: 10px; }
  .jail { position: relative; display: flex; align-items: center; gap: 12px; padding: 10px 12px; margin: 0; cursor: pointer; }
  .corners { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .corners > .small { flex: 1 0 100%; }
  .corner { width: 92px; min-height: 80px; display: grid; justify-items: center; align-content: center; gap: 6px; padding: 6px 4px; text-align: center; background: var(--surface-2); border: 2px solid var(--board-line, var(--line)); border-radius: var(--radius-sm); }
  .corner b { font-size: 0.8rem; line-height: 1.15; }
  .sub-rule { margin-left: 32px; padding-left: 14px; border-left: 2px solid var(--board-line); }

  .who-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(200px, 100%), 1fr)); gap: 8px; }
  .opt { display: flex; gap: 10px; align-items: flex-start; padding: 10px 12px; cursor: pointer; }
  .friends { display: grid; gap: 6px; margin-top: 8px; }
  .bots { display: flex; align-items: center; justify-content: space-between; gap: 12px 16px; margin-top: 10px; padding-top: 14px; border-top: 1px solid var(--line); }
  .bots .what { min-width: 0; }
  .bots strong { display: inline-flex; align-items: center; gap: 6px; }
  .count-bots { flex: none; display: inline-flex; align-items: center; gap: 6px; }
  .count-bots output { min-width: 1.6em; text-align: center; font-weight: 800; font-size: 1.15rem; font-variant-numeric: tabular-nums; }
  .step { width: 44px; height: 44px; padding: 0; font-size: 1.3rem; line-height: 1; }
  .chips { display: flex; flex-wrap: wrap; gap: 12px 10px; }
  .chip {
    position: relative; display: inline-flex; align-items: center; gap: 8px; min-height: 44px; padding: 4px 12px 4px 4px;
    cursor: pointer; max-width: 100%;
  }
  .chip.off { opacity: 0.6; cursor: not-allowed; }
  .chip .token { display: inline-flex; flex: none; }
  .chip .names { display: grid; min-width: 0; line-height: 1.15; }
  .chip .names > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

  .seg { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
  .seg label { position: relative; display: grid; justify-items: center; text-align: center; gap: 0; padding: 8px 4px; min-height: 48px; cursor: pointer; }
  .seg label .small { line-height: 1.2; }
  details summary { cursor: pointer; font-weight: 700; min-height: 44px; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; list-style: none; }
  details summary::-webkit-details-marker { display: none; }
  details summary::before { content: ''; border: 6px solid transparent; border-left: 8px solid currentColor; margin-right: -2px; transition: transform 0.15s; transform-origin: 4px 6px; }
  details[open] summary::before { transform: rotate(90deg); }
  .hand { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 10px; }
  .hand label { font-weight: 700; font-size: 0.9rem; }

  .sum { position: sticky; bottom: calc(8px + env(safe-area-inset-bottom)); z-index: 2; padding: 10px 14px; }
  .sum h2, .sum ul { display: none; }
  .tone-line { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; margin: 0 0 8px; }
  .sum .line { margin: 0 0 8px; display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  /* phones: the rules and who in two columns, titles only (the summary says the rest) */
  @media (max-width: 599px) {
    .who-row { grid-template-columns: 1fr 1fr; }
    .opt .block { display: none; }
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
  .friends .sub { margin: 4px 0 0; }
</style>
