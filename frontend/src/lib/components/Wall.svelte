<script lang="ts">
  import { api, ApiError } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import { errorMessage, formatDateTime, loc, t } from '$lib/i18n/index.svelte';
  import { CHIP } from '$lib/squares';
  import { toast } from '$lib/toast.svelte';
  import type { Board, Game, WallMessage } from '$lib/types';
  import Piece from './Piece.svelte';
  import RichText from './RichText.svelte';

  /**
   * The game wall. Plain text only (Svelte escapes it); "#Teis" style mentions of a square
   * become square chips. Unread messages are counted in the app only: there are no pushes.
   */
  let { game, board, visible, onread }: { game: Game; board: Board; visible: boolean; onread: () => void } = $props();
  const MAX = 500;
  let messages = $state<WallMessage[]>([]);
  let text = $state('');
  let busy = $state(false);
  let list: HTMLOListElement | undefined = $state();
  const lastId = $derived(messages.length ? messages[messages.length - 1].id : 0);
  const author = (id: number) => game.participants.find((p) => p.id === id);

  // reload when the game's activity changes (the live stream bumps it for every new message)
  let loadedFor = -1;
  $effect(() => {
    const activity = game.activity;
    if (activity !== loadedFor) {
      loadedFor = activity;
      load();
    }
  });
  $effect(() => {
    if (visible && lastId && (game.unread_messages ?? 0) > 0) markRead();
  });

  async function load() {
    try {
      const fresh = await api<WallMessage[]>(`/games/${game.id}/messages?limit=200`);
      const atBottom = list ? list.scrollHeight - list.scrollTop - list.clientHeight < 40 : true;
      messages = fresh;
      if (atBottom) queueMicrotask(() => list?.scrollTo({ top: list.scrollHeight }));
    } catch {
      /* the next activity change retries */
    }
  }
  async function markRead() {
    await api(`/games/${game.id}/messages/read`, { method: 'POST', body: { id: lastId } }).catch(() => {});
    onread();
  }
  async function send(e: SubmitEvent) {
    e.preventDefault();
    if (!text.trim() || busy) return;
    busy = true;
    try {
      const m = await api<WallMessage>(`/games/${game.id}/messages`, { method: 'POST', body: { text } });
      messages = [...messages, m];
      text = '';
      queueMicrotask(() => list?.scrollTo({ top: list.scrollHeight }));
    } catch (err) {
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
    } finally {
      busy = false;
    }
  }
  async function remove(m: WallMessage) {
    const ok = await askConfirm({ title: t('wall.delete_title'), body: t('wall.delete_body'), confirm: t('wall.delete'), danger: true });
    if (!ok) return;
    await api(`/games/${game.id}/messages/${m.id}`, { method: 'DELETE' }).catch(() => {});
    await load();
  }
  function keydown(e: KeyboardEvent) {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) (e.currentTarget as HTMLTextAreaElement).form?.requestSubmit();
  }

  /** "#Teis" → chip when it matches a square's short or full name (accents and case ignored) */
  const norm = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
  const index = $derived.by(() => {
    const map = new Map<string, string>();
    for (const sq of board.squares) {
      if (!sq.price) continue;
      for (const name of [loc(sq.short), loc(sq.name)]) if (name) map.set(norm(name), sq.id);
    }
    return map;
  });
  function withChips(raw: string): string {
    return raw.replace(/#([\p{L}\p{N}][\p{L}\p{N}.'’-]*)/gu, (whole, word: string) => {
      const id = index.get(norm(word));
      return id ? CHIP(id) : whole;
    });
  }
</script>

<div class="card wall">
  {#if messages.length === 0}
    <p class="muted">{t('wall.empty')}</p>
  {:else}
    <ol bind:this={list} aria-label={t('wall.title')}>
      {#each messages as m (m.id)}
        {@const who = author(m.author)}
        <li class:mine={m.mine}>
          <span class="meta small">
            {#if who}<Piece piece={who.piece} color={who.color} size={18} />{/if}
            <strong>{who?.name ?? '—'}</strong>
            <time class="muted" datetime={m.created_at}>{formatDateTime(m.created_at)}</time>
            {#if m.mine && !m.deleted}<button class="link small" onclick={() => remove(m)}>{t('wall.delete')}</button>{/if}
          </span>
          {#if m.deleted}
            <p class="muted small"><em>{t('wall.deleted')}</em></p>
          {:else}
            <p class="text"><RichText text={withChips(m.text ?? '')} {board} /></p>
          {/if}
        </li>
      {/each}
    </ol>
  {/if}
  {#if game.status !== 'abandoned'}
    <form onsubmit={send} class="compose">
      <label for="wall-text">{t('wall.write')}</label>
      <textarea id="wall-text" rows="2" maxlength={MAX} bind:value={text} onkeydown={keydown} aria-describedby="wall-help" placeholder={t('wall.placeholder')}></textarea>
      <div class="spread">
        <span id="wall-help" class="muted small">{t('wall.help', { n: MAX - text.length })}</span>
        <button type="submit" class="small" disabled={busy || !text.trim()}>{t('wall.send')}</button>
      </div>
    </form>
  {/if}
</div>

<style>
  .wall { display: grid; gap: 12px; }
  ol { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; max-height: 52dvh; overflow: auto; }
  li { padding: 8px 10px; border-radius: var(--radius-sm); background: var(--surface-2); }
  li.mine { border-left: 4px solid var(--accent); }
  .meta { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .meta button { margin-left: auto; }
  .text { margin: 4px 0 0; white-space: pre-wrap; overflow-wrap: anywhere; }
  .compose { display: grid; gap: 6px; }
  .compose label { font-weight: 700; }
  textarea { resize: vertical; }
</style>
