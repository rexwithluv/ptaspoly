<script lang="ts">
  import Icon from '$lib/components/Icon.svelte';
  import BotBadge from '$lib/components/BotBadge.svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import CopyLink from '$lib/components/CopyLink.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import Sheet from '$lib/components/Sheet.svelte';
  import type { FriendRow, Overview } from '$lib/friends.svelte';
  import { toast } from '$lib/toast.svelte';
  import { askConfirm } from '$lib/confirm.svelte';
  import { errorMessage, loc, t } from '$lib/i18n/index.svelte';
  import type { Game } from '$lib/types';

  let { game, onchange }: { game: Game; onchange: (g: Game) => void } = $props();
  let error = $state<string | null>(null);
  let invite = $state<string | null>(null);
  const me = $derived(game.participants.find((p) => p.is_me));
  const shareLink = $derived(page.url.origin + page.url.pathname);
  const timeoutLabel = $derived(
    game.settings.turn_timeout_minutes < 1440
      ? t('new.hours', { n: game.settings.turn_timeout_minutes / 60 })
      : t('new.days', { n: game.settings.turn_timeout_minutes / 1440 })
  );

  async function run(fn: () => Promise<void>) {
    error = null;
    try { await fn(); } catch (err) { error = errorMessage(err instanceof ApiError ? err.code : undefined); }
  }
  const join = () => run(async () => onchange(await api(`/games/${game.id}/join`, { method: 'POST', body: {} })));
  const start = () => run(async () => onchange(await api(`/games/${game.id}/start`, { method: 'POST' })));
  const leave = () => run(async () => { await api(`/games/${game.id}/leave`, { method: 'POST' }); goto(`${base}/games`); });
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
  const seatsLeft = $derived((game.settings.max_players ?? 6) - game.participants.length);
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
  const createInvite = () => run(async () => {
    invite = (await api('/invitations', { method: 'POST', body: { max_uses: 5, expires_days: 7, game_id: game.id } })).link;
  });
</script>

<div class="narrow stack">
  <h1>{game.name}</h1>
  <p class="muted">{#if game.public}<span class="badge">{t('lobby.public')}</span> {/if}{t('lobby.title')} · {t('lobby.settings', { timeout: timeoutLabel, cash: game.settings.rules.starting_cash })}</p>
  {#if game.public}<p class="small muted">{t('lobby.public_help')}</p>{/if}
  {#if game.board}<a class="btn secondary see" href="{base}/boards/{game.board_id}"><Icon name="board" />{t('boards.see_named', { name: loc(game.board.name) })}</a>{/if}
  <ErrorBox message={error} />
  <ul class="card players">
    {#each game.participants as p (p.id)}
      <li class="row"><Piece piece={p.piece} color={p.color} /> <strong>{p.name}</strong> {#if p.is_bot}<BotBadge />{/if} {#if p.is_creator}<Icon name="crown" label={t('lobby.creator')} />{/if}
        {#if me?.is_creator && !p.is_me}<button class="small secondary remove" onclick={() => remove(p)} aria-label={t('lobby.remove_named', { name: p.name })}>{t('lobby.remove')}</button>{/if}</li>
    {/each}
  </ul>
  {#if me?.is_creator && seatsLeft > 0}
    <div class="add-bot">
      <button class="secondary" onclick={addBot} aria-describedby="add-bot-help"><Icon name="bot" /> {t('lobby.add_bot')}</button>
      <p class="small muted" id="add-bot-help">{t('lobby.add_bot_help')}</p>
    </div>
  {/if}
  {#if !me}
    <button onclick={join}>{t('lobby.join')}</button>
  {:else}
    <div class="card stack">
      <CopyLink value={shareLink} label={t('lobby.share')} title={game.name} />
      {#if seatsLeft > 0}
        <button class="secondary friends-btn" onclick={openFriends}><Icon name="people" /> {t('friends.invite_friends')}</button>
      {/if}
      <p class="small">{t('lobby.invite_new')}</p>
      <button class="secondary" onclick={createInvite}>{t('lobby.create_invite')}</button>
      {#if invite}<CopyLink value={invite} label={t('admin.link')} title={game.name} autocopy />{/if}
    </div>
    {#if me.is_creator}
      <button onclick={start} disabled={game.participants.length < 2}>{t('lobby.start')}</button>
      {#if game.participants.length < 2}<p class="muted small">{t('lobby.need_players')}</p>{/if}
    {:else}
      <p class="muted">{t('lobby.waiting_creator')}</p>
    {/if}
    <button class="quiet danger leave" onclick={leave}><Icon name="alert" />{t('lobby.leave')}</button>
  {/if}
</div>

{#if friendsOpen}
  <Sheet label={t('friends.invite_friends')} onclose={() => (friendsOpen = false)}>
    <div class="row head">
      <h2>{t('friends.invite_friends')}</h2>
      <button type="button" class="small secondary" onclick={() => (friendsOpen = false)}>{t('common.close')}</button>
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
      <button onclick={inviteFriends} disabled={!picked.length}>{t('friends.invite_n', { n: picked.length })}</button>
      <p class="small muted center">{t('friends.seats_left', { n: seatsLeft })}</p>
    {/if}
  </Sheet>
{/if}

<style>
  .head { justify-content: space-between; }
  .head h2 { margin: 0; font-size: 1.15rem; }
  .friends-btn { justify-self: start; }
  .friends { list-style: none; margin: 0; padding: 0; display: grid; gap: 2px; }
  .friend { display: flex; align-items: center; gap: 10px; min-height: 48px; font-weight: 400; cursor: pointer; border-bottom: 1px solid var(--line); }
  .friend .token { display: inline-flex; flex: none; }
  .friend .names { display: grid; min-width: 0; }
  .friend .names > * { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .center { text-align: center; }
  .players { list-style: none; margin: 12px 0 0; display: grid; gap: 8px; }
  .remove { margin-left: auto; }
  /* buttons on their own line keep their width, not the column's */
  .see, .leave { display: flex; width: fit-content; max-width: 100%; text-align: left; }
  .add-bot { display: grid; gap: 4px; justify-items: start; }
  .add-bot p { margin: 0; }
</style>
