<script lang="ts">
  import { APP_NAME } from '$lib/brand';
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { api } from '$lib/api';
  import { formatDateTime, t } from '$lib/i18n/index.svelte';
  import { turns } from '$lib/turns.svelte';

  // the layout keeps your games fresh (live stream) for the header too: the list just shows them
  const games = $derived(turns.loaded ? turns.games : null);
  const waiting = $derived(games?.filter((g) => g.my_turn).length ?? 0);
  let inviteLink = $state<string | null>(null);
  let copied = $state(false);

  onMount(() => {
    let onboarded = false;
    try { onboarded = localStorage.getItem('casina.onboarding') === 'done'; } catch { /* ignore */ }
    if (!onboarded) goto(`${base}/welcome`, { replaceState: true });
  });

  async function invite() {
    const inv = await api<{ link: string }>('/invitations', { method: 'POST', body: { max_uses: 1, expires_days: 7 } });
    inviteLink = inv.link;
  }
  async function copy() {
    if (!inviteLink) return;
    await navigator.clipboard.writeText(inviteLink);
    copied = true;
  }
</script>

<svelte:head><title>{waiting ? `(${waiting}) ` : ''}{APP_NAME}</title></svelte:head>

<div class="container stack">
  <div class="row" style="justify-content:space-between">
    <h1>{t('games.title')}</h1>
    <a class="btn" href="{base}/games/new">＋ {t('games.new')}</a>
  </div>

  {#if games === null}
    <p class="muted">{t('common.loading')}</p>
  {:else if games.length === 0}
    <div class="card center stack"><p>{t('games.empty')}</p></div>
  {:else}
    <ul class="list">
      {#each games as g (g.id)}
        <li>
          <a class="card game" class:turn={g.my_turn} href="{base}/games/{g.id}">
            <div class="row" style="justify-content:space-between">
              <strong>{g.name}</strong>
              {#if g.my_turn}<span class="badge turn">{t('games.your_turn')}</span>
              {:else if g.status === 'lobby'}<span class="badge">{t('games.lobby')}</span>
              {:else if g.status === 'finished'}<span class="badge">{t('games.finished')}</span>{/if}
            </div>
            <div class="muted small">
              {#if g.status === 'active' && !g.my_turn && g.current_player}{t('games.waiting_for', { name: g.current_player })} · {/if}
              {#if g.status === 'active' && g.turn_deadline}{t('games.deadline', { when: formatDateTime(g.turn_deadline) })} · {/if}
              {#if g.winner}{t('games.winner', { name: g.winner })} · {/if}
              {g.players.join(', ')}
            </div>
            {#if g.unread || g.unread_messages || g.open_auctions || g.incoming_trades}
              <div class="row flags">
                {#if g.unread}<span class="badge info">{t('games.unread', { n: g.unread })}</span>{/if}
                {#if g.unread_messages}<span class="badge">{t('games.messages', { n: g.unread_messages })}</span>{/if}
                {#if g.open_auctions}<span class="badge warn">{t('games.auctions', { n: g.open_auctions })}</span>{/if}
                {#if g.incoming_trades}<span class="badge turn">{t('games.trades', { n: g.incoming_trades })}</span>{/if}
              </div>
            {/if}
          </a>
        </li>
      {/each}
    </ul>
  {/if}

  <div class="card stack">
    <button class="secondary" onclick={invite}>✉️ {t('games.invite_friend')}</button>
    {#if inviteLink}
      <div class="row"><input readonly value={inviteLink} onfocus={(e) => e.currentTarget.select()} />
        <button class="small" onclick={copy}>{copied ? t('common.copied') : t('common.copy')}</button></div>
    {/if}
  </div>
</div>

<style>
  .list { list-style: none; padding: 0; margin: 0; display: grid; gap: 10px; }
  .game { display: block; color: inherit; text-decoration: none; }
  .game.turn { border: 2px solid var(--accent); }
  .game { transition: transform 0.15s ease; }
  .game:hover { transform: translateY(-2px); }
  .flags { margin-top: 6px; gap: 6px; }
</style>
