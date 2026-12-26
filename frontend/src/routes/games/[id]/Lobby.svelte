<script lang="ts">
  import Icon from '$lib/components/Icon.svelte';
  import BoardPreview from '$lib/components/BoardPreview.svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import CopyLink from '$lib/components/CopyLink.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import RulesSheet from '$lib/components/RulesSheet.svelte';
  import Sheet from '$lib/components/Sheet.svelte';
  import ToneBadge from '$lib/components/ToneBadge.svelte';
  import type { FriendRow, Overview } from '$lib/friends.svelte';
  import { askDoor, door } from '$lib/door.svelte';
  import { toast } from '$lib/toast.svelte';
  import { askConfirm } from '$lib/confirm.svelte';
  import { errorMessage, loc, t } from '$lib/i18n/index.svelte';
  import { houseRules, ruleLines, ruleParams } from '$lib/rules';
  import type { Board, Game, GameState } from '$lib/types';

  /* The waiting room: the table with its seats, the game you are about to play, and the way in or to start. */
  let { game, board, onchange }: { game: Game; board: Board; onchange: (g: Game) => void } = $props();
  const WIDE = 1000;
  let error = $state<string | null>(null);
  let invite = $state<string | null>(null);
  // notices rise above the bar held at the bottom of a phone or a tablet
  let width = $state(0), dockHeight = $state(0);
  $effect(() => {
    if (!width || width >= WIDE) return;
    document.documentElement.style.setProperty('--toast-lift', `${dockHeight}px`);
    return () => document.documentElement.style.removeProperty('--toast-lift');
  });
  const me = $derived(game.participants.find((p) => p.is_me));
  const shareLink = $derived(page.url.origin + page.url.pathname);
  const host = $derived(game.participants.find((p) => p.is_creator));
  const seats = $derived(Math.max(game.settings.max_players ?? 6, game.participants.length));
  const rules = $derived(game.settings.rules as GameState['rules']);
  const minutes = $derived(game.settings.turn_timeout_minutes);
  // the clock and the money, always the first two lines; the rest is what makes this game different
  const basics = $derived(ruleLines(rules, minutes).slice(0, 2));
  let rulesOpen = $state(false);
  let shareOpen = $state(false);

  /** one thing at a time: a second press while the first is on its way does nothing */
  let busy = $state(false);
  async function run(fn: () => Promise<void>) {
    if (busy) return;
    busy = true;
    error = null;
    try { await fn(); } catch (err) { error = errorMessage(err instanceof ApiError ? err.code : undefined); } finally { busy = false; }
  }
  const join = () => run(async () => onchange(await api(`/games/${game.id}/join`, { method: 'POST', body: {} })));
  const start = () => run(async () => onchange(await api(`/games/${game.id}/start`, { method: 'POST' })));
  /** who created the room is asked first: it passes to somebody else, or goes with them */
  async function leave() {
    if (me?.is_creator) {
      const heir = game.participants.find((p) => !p.is_me && !p.is_bot);
      if (!(await askConfirm(heir
        ? { title: t('lobby.leave_title'), body: t('lobby.leave_heir', { name: heir.name }), confirm: t('lobby.leave') }
        : { title: t('lobby.leave_title'), body: t('lobby.leave_last'), confirm: t('lobby.leave_delete'), danger: true }))) return;
    }
    await run(async () => {
      await api(`/games/${game.id}/leave`, { method: 'POST' });
      await goto(`${base}/games`);
    });
  }
  /* the creator takes someone out of the room before it starts (#34): they cannot come back */
  async function remove(p: Game['participants'][number]) {
    // a bot (#250) can be added again at any time: no question
    if (!p.is_bot && !(await askConfirm({ title: t('lobby.remove_title', { name: p.name }), body: t('lobby.remove_body'),
      confirm: t('lobby.remove'), danger: true }))) return;
    await run(async () => {
      await api(`/games/${game.id}/participants/${p.id}/remove`, { method: 'POST' });
      onchange(await api(`/games/${game.id}`));
    });
  }
  // friends (#26): seat them straight away; whoever is already in the room shows ticked and fixed
  let friendsOpen = $state(false);
  let friends = $state<FriendRow[] | null>(null);
  let picked = $state<number[]>([]);
  const seatsLeft = $derived(seats - game.participants.length);
  /* bots (#250): the creator fills a free seat with one; the server plays it */
  const addBot = () => run(async () => {
    const g = await api<Game>(`/games/${game.id}/bots`, { method: 'POST' });
    onchange(g);
    const bot = g.participants.filter((p) => p.is_bot).at(-1);
    if (bot) toast(t('lobby.bot_added', { name: bot.name }), 'good');
  });
  const inRoom = (f: FriendRow) => game.participants.some((p) => (f.username && p.username === f.username) || (!f.username && p.name === f.name));
  const openFriends = () => run(async () => {
    picked = [];
    friendsOpen = true;
    friends = (await api<Overview>('/friends')).friends;
  });
  const inviteFriends = () => run(async () => {
    const chosen = friends?.filter((f) => picked.includes(f.id)) ?? [];
    const r = await api<{ added: number[] }>(`/friends/invite/${game.id}`, { method: 'POST', body: { user_ids: picked } });
    friendsOpen = false;
    onchange(await api(`/games/${game.id}`));
    const names = chosen.filter((f) => r.added.includes(f.id)).map((f) => f.name).join(', ');
    toast(names ? t('friends.invited_ok', { game: game.name, names }) : t('friends.invited_none'), names ? 'good' : 'info', 6000);
  });
  /* a board with tokens of its own: swap yours for one nobody holds, until the game starts */
  let piecesOpen = $state(false);
  const holder = (piece: string) => game.participants.find((p) => p.piece === piece);
  const choosePiece = (piece: string) => run(async () => {
    onchange(await api(`/games/${game.id}/piece`, { method: 'POST', body: { piece } }));
    piecesOpen = false;
  });
  const INVITE = { max_uses: 5, expires_days: 7 };
  const createInvite = () => run(async () => {
    invite = (await api('/invitations', { method: 'POST', body: { ...INVITE, game_id: game.id } })).link;
  });
</script>

{#snippet table()}
  <section class="card table" aria-labelledby="lobby-table">
    <div class="title">
      <h2 id="lobby-table">{t('lobby.table')}</h2>
      <span class="muted">{t('lobby.seats', { n: game.participants.length, max: seats })}</span>
    </div>
    <ul class="players">
      {#each game.participants as p (p.id)}
        <li>
          <Piece piece={p.piece} color={p.color} size={36} />
          <span class="who">
            <strong>{p.name}</strong>
            {#if p.is_bot}<span class="tag"><Icon name="bot" /> {t('bot.badge')}</span>
            {:else if p.is_creator}<span class="tag"><Icon name="crown" /> {t('lobby.creator_tag')}</span>
            {:else if p.is_me}<span class="tag">{t('common.you')}</span>{/if}
          </span>
          {#if me?.is_creator && !p.is_me}<button class="plain remove" onclick={() => remove(p)} aria-label={t('lobby.remove_named', { name: p.name })}><Icon name="close" /></button>{/if}
        </li>
      {/each}
      {#each { length: Math.max(0, seatsLeft) }, i (i)}
        <li class="free"><span class="ring" aria-hidden="true"></span>{t('lobby.free')}</li>
      {/each}
    </ul>
    {#if me && game.pieces?.length}
      <button class="secondary mine" onclick={() => (piecesOpen = true)}>
        <span aria-hidden="true" class="token"><Piece piece={me.piece} color={me.color} size={34} ring /></span>
        <span>{t('lobby.change_piece')}<span class="small muted">{t('lobby.your_piece')}: {t(`piece.${me.piece}`)}</span></span>
      </button>
    {/if}
    {#if me}
      <div class="fill">
        {#if seatsLeft > 0}
          <button class="secondary" onclick={openFriends}><Icon name="people" size="1.6em" />{t('friends.invite_friends')}</button>
          {#if me.is_creator}<button class="secondary" onclick={addBot} disabled={busy}><Icon name="bot" size="1.6em" />{t('lobby.add_bot')}</button>{/if}
        {/if}
        <button class="secondary" onclick={() => { askDoor(); shareOpen = true; }}><Icon name="share" size="1.6em" />{t('lobby.share_link')}</button>
      </div>
    {/if}
  </section>
{/snippet}

{#snippet about()}
  <section class="card about" aria-labelledby="lobby-game">
    <h2 id="lobby-game">{t('lobby.this_game')}</h2>
    <div class="board">
      <span class="mini"><BoardPreview squares={board.squares} groups={board.groups} emblem={board.emblem} board={board.id} /></span>
      <div>
        <strong>{loc(board.name)}</strong>
        {#if game.tone}<ToneBadge tone={game.tone} />{/if}
        {#each basics as line (line.key)}<span class="muted">{t(line.key, ruleParams(line.params))}</span>{/each}
      </div>
    </div>
    {#if game.tone === 'adult'}<p class="small adults">{t('tone.adult_help')}</p>{/if}
    <ul class="house">
      {#each houseRules(rules, minutes) as line (line.key)}<li><Icon name={line.icon} size="1.3em" />{t(line.key, ruleParams(line.params))}</li>{/each}
    </ul>
    <button class="secondary small" onclick={() => (rulesOpen = true)}>{t('lobby.all_rules')}</button>
  </section>
{/snippet}

<div class="container room" bind:clientWidth={width}>
  <h1>{game.name}</h1>
  <p class="muted sub">{t('lobby.title')}{#if game.public}{' '}<span class="badge">{t('lobby.public')}</span>{/if}</p>
  {#if game.public}<p class="small muted sub">{t('lobby.public_help')}</p>{/if}
  <div class="cols">
    <!-- who arrives with the link sees first what they are joining -->
    {#if me}{@render table()}{@render about()}{:else}{@render about()}{@render table()}{/if}
    {#if me}<button class="quiet danger small leave" onclick={leave} disabled={busy}><Icon name="alert" />{t('lobby.leave')}</button>{/if}
    <div class="dock" data-dock bind:clientHeight={dockHeight}>
      <ErrorBox message={error} />
      {#if !me && seatsLeft <= 0}
        <p><strong>{t('lobby.full')}</strong></p>
        <p class="muted">{t('lobby.full_help')}</p>
      {:else if !me}
        <button class="big" onclick={join} disabled={busy}>{t('lobby.join')}</button>
      {:else if me.is_creator}
        <button class="big" onclick={start} disabled={busy || game.participants.length < 2} aria-describedby={game.participants.length < 2 ? 'need-players' : undefined}>{t('lobby.start')}</button>
        {#if game.participants.length < 2}<p class="muted" id="need-players">{t('lobby.need_players')}</p>{/if}
      {:else}
        <p><strong>{host ? t('lobby.waiting_for', { name: host.name }) : t('lobby.waiting_creator')}</strong></p>
        <p class="muted">{t('lobby.waiting_help')}</p>
      {/if}
    </div>
  </div>
</div>

{#if rulesOpen}<RulesSheet {rules} turnMinutes={minutes} onclose={() => (rulesOpen = false)} />{/if}

{#if piecesOpen && game.pieces}
  <Sheet label={t('lobby.pieces_title')} onclose={() => (piecesOpen = false)}>
    <div class="title">
      <h2>{t('lobby.pieces_title')}</h2>
      <button type="button" class="plain x" aria-label={t('common.close')} onclick={() => (piecesOpen = false)}><Icon name="close" size="1.3em" /></button>
    </div>
    <p class="muted">{t('lobby.pieces_help')}</p>
    <ErrorBox message={error} />
    <ul class="pieces">
      {#each game.pieces as p (p.piece)}
        {@const who = holder(p.piece)}
        <li><button type="button" class="choice piecebtn" class:on={who?.is_me} aria-pressed={!!who?.is_me} disabled={!!who && !who.is_me} onclick={() => choosePiece(p.piece)}>
          <span aria-hidden="true" class="token"><Piece piece={p.piece} color={p.color} size={46} ring /></span>
          <span class="names"><strong>{t(`piece.${p.piece}`)}</strong>{#if who}<span class="small muted">{who.is_me ? t('common.you') : who.name}</span>{/if}</span>
        </button></li>
      {/each}
    </ul>
  </Sheet>
{/if}

{#if shareOpen}
  <Sheet label={t('lobby.share_link')} onclose={() => (shareOpen = false)}>
    <div class="title">
      <h2>{t('lobby.share_link')}</h2>
      <button type="button" class="plain x" aria-label={t('common.close')} onclick={() => (shareOpen = false)}><Icon name="close" size="1.3em" /></button>
    </div>
    <CopyLink value={shareLink} label={t(door.open ? 'lobby.share_all' : 'lobby.share')} title={game.name} />
    {#if door.open}<p class="muted">{t('lobby.share_all_help')}</p>
    {:else}
    <hr />
    <h3>{t('lobby.invite_new')}</h3>
    <p class="muted">{t('lobby.invite_new_help', { n: INVITE.max_uses, days: INVITE.expires_days })}</p>
    <ErrorBox message={error} />
    {#if invite}<CopyLink value={invite} label={t('admin.link')} title={game.name} autocopy />
    {:else}<button class="secondary" onclick={createInvite} disabled={busy}>{t('lobby.create_invite')}</button>{/if}
    {/if}
  </Sheet>
{/if}

{#if friendsOpen}
  <Sheet label={t('friends.invite_friends')} onclose={() => (friendsOpen = false)}>
    <div class="title">
      <h2>{t('friends.invite_friends')}</h2>
      <button type="button" class="plain x" aria-label={t('common.close')} onclick={() => (friendsOpen = false)}><Icon name="close" size="1.3em" /></button>
    </div>
    {#if friends && !friends.length}
      <p>{t('friends.empty_title')}</p>
      <a class="btn secondary" href="{base}/friends#anadir">{t('friends.tab.add')}</a>
    {:else if friends}
      <ul class="friends">
        {#each friends as f (f.id)}
          {@const here = inRoom(f)}
          <li><label class="friend">
            {#if here}<input type="checkbox" checked disabled />
            {:else}<input type="checkbox" value={f.id} bind:group={picked} disabled={!picked.includes(f.id) && picked.length >= seatsLeft} />{/if}
            <span aria-hidden="true" class="token"><Piece piece={f.piece} color={f.color} size={30} /></span>
            <span class="names"><strong>{f.name}</strong><span class="small muted">{[f.username ? `@${f.username}` : '', f.pronouns ?? '', here ? t('friends.in_room') : ''].filter(Boolean).join(' · ')}</span></span>
          </label></li>
        {/each}
      </ul>
      <button onclick={inviteFriends} disabled={busy || !picked.length}>{picked.length ? t('friends.invite_n', { n: picked.length }) : t('friends.invite_who')}</button>
      <p class="small muted center">{t('friends.seats_left', { n: seatsLeft })}</p>
    {/if}
  </Sheet>
{/if}

<style>
  .room { max-width: 672px; }
  .room > h1 { margin: 8px 0 2px; }
  .sub { margin: 0 0 6px; }
  .cols { display: grid; gap: 14px; margin-top: 14px; }
  section { display: grid; gap: 12px; align-content: start; min-width: 0; }
  h2, h3, .dock p { margin: 0; }
  .title { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .title h2 { font-size: 1.2rem; }
  .x { flex: none; width: 44px; height: 44px; margin: -8px -8px -8px 0; }

  /* the seats: two or three across, taken ones first; a free one says so and has a dashed edge */
  .players { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(max(148px, 30%), 1fr)); gap: 8px; }
  .players li {
    display: flex; align-items: center; gap: 6px; min-height: 58px; min-width: 0; padding: 6px 0 6px 8px;
    border: 1.5px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-2);
  }
  .players :global(svg) { flex: none; }
  .players .free { border: 1.5px dashed var(--control); background: none; color: var(--muted); }
  .ring { width: 36px; height: 36px; flex: none; border: 1.5px dashed var(--control); border-radius: 50%; }
  .who { flex: 1; min-width: 0; display: grid; line-height: 1.2; }
  .who strong { overflow-wrap: anywhere; }
  .tag { display: flex; align-items: center; gap: 4px; color: var(--muted); font-size: 0.85rem; }
  .remove { flex: none; width: 28px; margin-left: -8px; height: 44px; color: var(--muted); }
  .remove:hover { color: var(--text); }

  /* the ways to fill the table, all the same size */
  .mine { display: flex; align-items: center; justify-content: flex-start; gap: 12px; width: 100%; padding: 8px 12px; text-align: left; }
  .mine > span:last-child { display: grid; gap: 1px; }
  .mine .small { font-family: var(--f-body); font-weight: 400; text-transform: none; letter-spacing: 0; }
  .pieces { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); gap: 12px; }
  .piecebtn { display: grid; justify-items: center; align-content: start; gap: 6px; width: 100%; height: 100%; min-height: 104px; padding: 10px 4px; }
  .piecebtn .names { display: grid; justify-items: center; min-width: 0; max-width: 100%; overflow-wrap: anywhere; font-size: 0.9rem; line-height: 1.2; text-align: center; }
  /* someone holds it: the drawing fades, never its name or whose it is */
  .piecebtn.piecebtn.piecebtn.piecebtn:disabled { opacity: 1; border-style: dashed; background: none; cursor: default; }
  .piecebtn:disabled .token { opacity: 0.4; }
  .fill { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 8px; }
  .fill button { flex-direction: column; gap: 5px; min-height: 76px; padding: 8px 4px; font-size: 0.88rem; line-height: 1.15; text-align: center; }

  .board { display: grid; grid-template-columns: 96px minmax(0, 1fr); gap: 14px; align-items: center; }
  .board > div { display: grid; gap: 2px; }
  .board strong { font-size: 1.05rem; }
  .adults { margin: 10px 0 0; }
  .house { list-style: none; margin: 0; padding: 12px 0 0; display: grid; gap: 6px; border-top: 1px solid var(--line); }
  .house li { display: flex; align-items: center; gap: 8px; }
  .about > button { justify-self: start; }
  .leave { justify-self: center; }

  /* the next step stays at hand at the bottom of a phone or a tablet, however long the room is */
  .dock {
    position: sticky; bottom: 0; z-index: 5; display: grid; gap: 6px; text-align: center; margin: 0 -16px;
    padding: 10px 16px calc(14px + env(safe-area-inset-bottom)); background: var(--surface); border-top: 2.5px solid var(--text);
  }
  @media (min-width: 680px) { .dock { margin: 0; border: 2.5px solid var(--text); border-bottom: 0; border-radius: var(--radius) var(--radius) 0 0; } }
  @media (min-width: 1000px) {
    .room { max-width: 1140px; }
    .cols { grid-template-columns: minmax(0, 1.6fr) minmax(0, 1fr); grid-template-rows: auto auto 1fr; gap: 14px 18px; align-items: start; }
    .table { grid-area: 1 / 1 / -1 / 2; }
    .about { grid-area: 1 / 2; }
    .dock { grid-area: 2 / 2; position: static; padding: 0; border: 0; background: none; }
    .leave { grid-area: 3 / 2; }
  }

  hr { width: 100%; margin: 2px 0; border: 0; border-top: 1px solid var(--line); }
  h3 { font-size: 1rem; }
  h3 + p { margin: -6px 0 0; }
  .friends { list-style: none; margin: 0; padding: 0; display: grid; gap: 2px; }
  .friend { display: flex; align-items: center; gap: 10px; min-height: 48px; font-weight: 400; cursor: pointer; border-bottom: 1px solid var(--line); }
  .friend .token { display: inline-flex; flex: none; }
  .friend .names { display: grid; min-width: 0; }
  .friend .names > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .center { text-align: center; }
</style>
