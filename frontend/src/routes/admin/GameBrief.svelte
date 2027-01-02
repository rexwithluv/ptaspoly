<script lang="ts">
  /* A game at a glance, under its row of the panel: who is ahead and where it is, without opening the board. */
  import { base } from '$app/paths';
  import Icon from '$lib/components/Icon.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import { closeAsk, pauseAsk, startAsk } from '$lib/adminasks';
  import { api, ApiError } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import { errorMessage, formatDateTime, loc, t } from '$lib/i18n/index.svelte';
  import { ptas } from '$lib/money';
  import { toast } from '$lib/toast.svelte';
  import type { Filter, GameBrief, GameRow } from './types';

  // on a wide screen the row above already has the last move and «Mirar»
  let { game, filter, wide, onchanged }: { game: GameRow; filter: Filter; wide: boolean; onchanged: () => void } = $props();
  let busy = $state(false);
  let brief = $state<GameBrief | null>(null);
  let failed = $state(false);
  async function load() {
    failed = false;
    try { brief = await api<GameBrief>(`/admin/games/${game.id}/brief`); } catch { failed = true; }
  }
  $effect(() => { load(); });
  const ASKS = { pause: pauseAsk, resume: null, start: startAsk, close: closeAsk };
  async function run(what: keyof typeof ASKS) {
    const ask = ASKS[what];
    if (ask && !(await askConfirm(ask(game.name)))) return;
    busy = true;
    try {
      await api(`/admin/games/${game.id}${what === 'close' ? '' : `/${what}`}`, { method: what === 'close' ? 'DELETE' : 'POST' });
      toast(t(`admin.${what}.done`), 'good');
    } catch (e) {
      toast(errorMessage(e instanceof ApiError ? e.code : undefined), 'error');
    } finally {
      busy = false;
      onchanged(); // also when it failed: somebody may have started the room, or come back, meanwhile
    }
  }
  const facts = $derived(!brief ? [] : [
    [t('admin.g.brief.board'), loc(brief.board_name)],
    [t('admin.g.brief.started'), brief.started_at ? formatDateTime(brief.started_at) : t('admin.g.brief.not_started')],
    ...(game.status === 'active' ? [
      ...(wide ? [] : [[t('admin.g.col.last'), formatDateTime(game.last_activity_at)]]),
      ...(brief.auctions ? [[t('admin.g.brief.auctions'), String(brief.auctions)]] : [])
    ] : [])
  ]);
</script>

<div class="brief">
  {#if failed}
    <p class="error" role="alert">{t('err.generic')} <button class="small secondary" onclick={load}>{t('common.retry')}</button></p>
  {:else if !brief}<p class="muted" role="status">{t('common.loading')}</p>
  {:else}
    <dl>{#each facts as [k, v] (k)}<div><dt>{k}</dt><dd>{v}</dd></div>{/each}</dl>
    <ul>
      {#each brief.players as p, i (i)}
        <li class:out={p.out}>
          <Piece piece={p.piece} color={p.color} size={32} />
          <span class="who">
            <span><strong>{p.name}</strong>
              {#if p.winner}<span class="badge">{t('admin.g.brief.winner')}</span>{/if}
              {#if p.bot}<span class="badge">{t('bot.badge')}</span>{/if}
              {#if p.current}<span class="badge turn">{t('admin.g.brief.turn')}</span>{/if}
              {#if p.autopilot}<span class="badge">{t('game.autopilot_badge')}</span>{/if}</span>
            {#if p.out}<span class="muted small">{t(p.out === 'left' ? 'admin.g.brief.left' : 'game.bankrupt')}</span>
            {:else if p.cash !== null}
              <span class="muted small">{t('admin.g.brief.cash', { amount: ptas(p.cash) })} · {t('admin.g.brief.properties', { n: p.properties })}{#if p.mortgaged}{' · '}{t('admin.g.brief.mortgaged', { n: p.mortgaged })}{/if}</span>
            {/if}
          </span>
          {#if !p.out && p.worth !== null}<span class="worth"><span class="muted small">{t('admin.g.brief.worth')}</span><strong>{ptas(p.worth)}</strong></span>{/if}
        </li>
      {/each}
    </ul>
  {/if}
  <div class="row wrap">
  {#if !wide}<a class="btn small" href="{base}/games/{game.id}?admin={filter}" aria-label={t('admin.g.watch_label', { name: game.name })}><Icon name="zoom" />{t('admin.g.watch')}</a>{/if}
  {#if game.status === 'active' && game.paused_at}
    <button class="small" disabled={busy} onclick={() => run('resume')}><Icon name="play" />{t('admin.resume')}</button>
  {:else if game.status === 'active'}
    <button class="small secondary" disabled={busy} onclick={() => run('pause')}><Icon name="pause" />{t('admin.pause')}</button>
  {:else if game.status === 'lobby' && !game.archived_at}
    <button class="small" disabled={busy || game.players.length < 2} onclick={() => run('start')}><Icon name="play" />{t('admin.start')}</button>
    <button class="small quiet danger" disabled={busy} onclick={() => run('close')}><Icon name="alert" />{t('admin.close')}</button>
    {#if game.players.length < 2}<span class="muted small">{t('admin.start.alone')}</span>{/if}
  {/if}
  </div>
</div>

<style>
  .brief { display: grid; gap: 12px; justify-items: start; padding: 12px; margin-bottom: 8px; background: var(--surface-2); border-radius: var(--radius-sm); text-align: left; }
  p, dl, dd, ul { margin: 0; }
  dl { display: flex; flex-wrap: wrap; gap: 8px 24px; }
  dt { font-size: 0.88rem; color: var(--muted); }
  dd { font-weight: 700; }
  ul { list-style: none; padding: 0; width: 100%; max-width: 640px; }
  li { display: flex; align-items: center; gap: 10px; padding: 8px 0; }
  li + li { border-top: 1px solid var(--line); }
  .who { flex: 1; min-width: 0; display: grid; gap: 2px; overflow-wrap: anywhere; }
  .worth { display: grid; justify-items: end; font-variant-numeric: tabular-nums; white-space: nowrap; }
</style>
