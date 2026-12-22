<script lang="ts">
  import { api, ApiError } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import { errorMessage, formatDateTime, loc, t } from '$lib/i18n/index.svelte';
  import { CHIP } from '$lib/squares';
  import { toast } from '$lib/toast.svelte';
  import type { Board, Game, WallMessage } from '$lib/types';
  import { ui } from '$lib/theme.svelte';
  import Icon from './Icon.svelte';
  import Piece from './Piece.svelte';
  import ReportSheet from './ReportSheet.svelte';
  import RichText from './RichText.svelte';

  /**
   * The game wall. Plain text only (Svelte escapes it); "#Teis" style mentions of a square
   * become square chips. Unread messages are counted in the app only: there are no pushes.
   * Other people's messages can be reported (#130): a quiet «Denunciar» that shows on hover or
   * focus (always on touch screens). A message the administration hid says so, for everyone.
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
      // follow the new messages only when you were already looking at the newest ones
      const atNewest = !list || (newFirst ? list.scrollTop < 40 : list.scrollHeight - list.scrollTop - list.clientHeight < 40);
      messages = fresh;
      if (atNewest) toNewest();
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
      toNewest();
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
  /** reporting someone else's message (#130); the administration (a spectator) never gets here */
  let reporting = $state<WallMessage | null>(null);
  const canReport = (m: WallMessage) => !m.mine && !m.deleted && !game.spectator;
  /**
   * With a keyboard and a mouse (a computer): Intro sends and Mayús+Intro starts a new line, as in
   * any chat. On a touch screen Intro is a new line and the button sends. Ctrl+Intro sends everywhere.
   */
  const keys = typeof window !== 'undefined' && window.matchMedia('(hover: hover) and (pointer: fine)').matches;
  function keydown(e: KeyboardEvent) {
    if (e.key !== 'Enter' || e.isComposing) return;
    if (e.ctrlKey || e.metaKey || (keys && !e.shiftKey)) {
      e.preventDefault();
      (e.currentTarget as HTMLTextAreaElement).form?.requestSubmit();
    }
  }
  /** newest on top (Ajustes): the list is shown upside down and the box to write goes above it */
  const newFirst = $derived(ui.chat_order === 'new_first');
  const shown = $derived(newFirst ? [...messages].reverse() : messages);
  /** where the newest message is: the bottom of the list, or its top */
  function toNewest() {
    queueMicrotask(() => list?.scrollTo({ top: newFirst ? 0 : list.scrollHeight }));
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

{#snippet composer()}
  {#if game.status !== 'abandoned'}
    <form onsubmit={send} class="compose">
      <!-- compact, so the messages keep the room: the label is for screen readers (the box has its placeholder) -->
      <label for="wall-text" class="hidden-label">{t('wall.write')}</label>
      <div class="row">
        <textarea id="wall-text" rows="2" maxlength={MAX} bind:value={text} onkeydown={keydown} aria-describedby="wall-help" placeholder={t('wall.placeholder')}></textarea>
        <button type="submit" class="small" disabled={busy || !text.trim()}>{t('wall.send')}</button>
      </div>
      <span id="wall-help" class="muted help">{t('wall.help', { n: MAX - text.length, keys })}</span>
    </form>
  {/if}
{/snippet}

<div class="card wall" class:new-first={newFirst}>
  {#if newFirst}{@render composer()}{/if}
  {#if messages.length === 0}
    <p class="muted">{t('wall.empty')}</p>
  {:else}
    <ol bind:this={list} aria-label={t('wall.title')}>
      {#each shown as m (m.id)}
        {@const who = author(m.author)}
        <li class:mine={m.mine}>
          <span class="meta small">
            {#if who}<Piece piece={who.piece} color={who.color} size={18} />{/if}
            <strong>{who?.name ?? '—'}</strong>
            <time class="muted" datetime={m.created_at}>{formatDateTime(m.created_at)}</time>
            {#if m.mine && !m.deleted}<button class="link small" onclick={() => remove(m)}>{t('wall.delete')}</button>{/if}
            {#if canReport(m)}
              <button type="button" class="link small report" onclick={() => (reporting = m)}
                aria-label={t('wall.report_named', { name: who?.name ?? '—' })}><Icon name="flag" /> {t('wall.report')}</button>
            {/if}
          </span>
          {#if m.hidden}
            <p class="muted small hidden-msg"><em>{t('wall.hidden')}</em></p>
          {:else if m.deleted}
            <p class="muted small"><em>{t('wall.deleted')}</em></p>
          {:else}
            <p class="text"><RichText text={withChips(m.text ?? '')} {board} /></p>
          {/if}
        </li>
      {/each}
    </ol>
  {/if}
  {#if !newFirst}{@render composer()}{/if}
</div>

{#if reporting}
  {@const who = author(reporting.author)}
  <ReportSheet
    target={{ kind: 'wall_message', id: reporting.id, name: who?.name ?? '—', excerpt: reporting.text,
      block: who?.username ? { nick: who.username } : null }}
    onclose={() => (reporting = null)}
    ondone={({ blocked }) => blocked && load()} />
{/if}

<style>
  /* a column: the messages take the room left and scroll on their own, the box to write stays in view.
     The game screen gives the card a height (--wall-list-max: none) so it fits the screen (#chat scroll). */
  .wall { display: flex; flex-direction: column; gap: 12px; }
  ol { list-style: none; margin: 0; padding: 0; display: grid; align-content: start; gap: 10px; flex: 1 1 auto; min-height: 0;
    max-height: var(--wall-list-max, 52dvh); overflow: auto; overscroll-behavior: contain; }
  .wall > p { flex: 1 1 auto; }
  li { padding: 8px 10px; border-radius: var(--radius-sm); background: var(--surface-2); }
  li.mine { border-left: 4px solid var(--accent); }
  .meta { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .meta button { margin-left: auto; }
  /* reporting is there when you look for it: on hover or focus, and always where there is no hover */
  .report { color: var(--muted); display: inline-flex; align-items: center; gap: 4px; min-height: 24px; opacity: 0; transition: opacity 0.15s; }
  li:hover .report, li:focus-within .report, .report:focus-visible { opacity: 1; }
  @media (hover: none) { .report { opacity: 1; } }
  .hidden-msg em { font-style: italic; }
  .text { margin: 4px 0 0; white-space: pre-wrap; overflow-wrap: anywhere; }
  .compose { display: grid; gap: 4px; flex-shrink: 0; }
  .hidden-label { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  .row { display: flex; gap: 8px; align-items: flex-end; }
  .row button { margin: 0; flex-shrink: 0; }
  textarea { flex: 1; min-width: 0; resize: vertical; }
  .help { font-size: 0.75rem; line-height: 1.3; }
</style>
