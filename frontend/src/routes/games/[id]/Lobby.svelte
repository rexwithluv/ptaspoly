<script lang="ts">
  import Icon from '$lib/components/Icon.svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Piece from '$lib/components/Piece.svelte';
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
    if (!(await askConfirm({ title: t('lobby.remove_title', { name: p.name }), body: t('lobby.remove_body'),
      confirm: t('lobby.remove'), danger: true }))) return;
    await run(async () => {
      await api(`/games/${game.id}/participants/${p.id}/remove`, { method: 'POST' });
      onchange(await api(`/games/${game.id}`));
    });
  }
  const createInvite = () => run(async () => {
    invite = (await api('/invitations', { method: 'POST', body: { max_uses: 5, expires_days: 7, game_id: game.id } })).link;
  });
</script>

<div class="narrow stack">
  <h1>{game.name}</h1>
  <p class="muted">{#if game.public}<span class="badge">{t('lobby.public')}</span> {/if}{t('lobby.title')} · {t('lobby.settings', { timeout: timeoutLabel, cash: game.settings.rules.starting_cash })}</p>
  {#if game.public}<p class="small muted">{t('lobby.public_help')}</p>{/if}
  {#if game.board}<p class="small"><a href="{base}/boards/{game.board_id}">{t('boards.see_named', { name: loc(game.board.name) })}</a></p>{/if}
  <ErrorBox message={error} />
  <ul class="card players">
    {#each game.participants as p (p.id)}
      <li class="row"><Piece piece={p.piece} color={p.color} /> <strong>{p.name}</strong> {#if p.is_creator}<Icon name="crown" label={t('lobby.creator')} />{/if}
        {#if me?.is_creator && !p.is_me}<button class="small secondary remove" onclick={() => remove(p)} aria-label={t('lobby.remove_named', { name: p.name })}>{t('lobby.remove')}</button>{/if}</li>
    {/each}
  </ul>
  {#if !me}
    <button onclick={join}>{t('lobby.join')}</button>
  {:else}
    <div class="card stack">
      <label class="small" for="share-link">{t('lobby.share')}</label>
      <input id="share-link" readonly value={shareLink} onfocus={(e) => e.currentTarget.select()} />
      <p class="small">{t('lobby.invite_new')}</p>
      <button class="secondary" onclick={createInvite}>{t('lobby.create_invite')}</button>
      {#if invite}<input readonly value={invite} aria-label={t('lobby.create_invite')} onfocus={(e) => e.currentTarget.select()} />{/if}
    </div>
    {#if me.is_creator}
      <button onclick={start} disabled={game.participants.length < 2}>{t('lobby.start')}</button>
      {#if game.participants.length < 2}<p class="muted small">{t('lobby.need_players')}</p>{/if}
    {:else}
      <p class="muted">{t('lobby.waiting_creator')}</p>
    {/if}
    <button class="link" onclick={leave}>{t('lobby.leave')}</button>
  {/if}
</div>

<style>
  .players { list-style: none; margin: 0; display: grid; gap: 8px; }
  .remove { margin-left: auto; }
</style>
