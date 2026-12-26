<script lang="ts">
  import { tick, untrack } from 'svelte';
  import { api, ApiError } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import { errorMessage, formatDateTime, loc, t } from '$lib/i18n/index.svelte';
  import { CHIP } from '$lib/squares';
  import { toast } from '$lib/toast.svelte';
  import type { Board, Game, WallMessage } from '$lib/types';
  import { ui } from '$lib/theme.svelte';
  import ChatText from './ChatText.svelte';
  import Icon from './Icon.svelte';
  import ChatImage from './ChatImage.svelte';
  import ChatImagePicker from './ChatImagePicker.svelte';
  import { newestOnly, withLoaded, withSent } from '$lib/chat-messages';
  import { imageFromClipboard, looksLikeImage, prepareImage, type PreparedImage } from '$lib/chat-image';
  import MentionPicker from './MentionPicker.svelte';
  import Piece from './Piece.svelte';
  import ReportSheet from './ReportSheet.svelte';
  import { keepUnsent, unsent } from '$lib/unsent';

  /**
   * The game wall. Plain text only (Svelte escapes it); "#Teis" style mentions of a square
   * become square chips and "@bea" style mentions of someone of the game flat tags (#217; writing
   * "@" opens a list to choose from). Unread messages are counted in the app only: the only pushes
   * are for whoever is mentioned.
   * Other people's messages can be reported (#130): a quiet «Denunciar» that shows on hover or
   * focus (always on touch screens). A message the administration hid says so, for everyone.
   */
  let { game, board, visible, onread }: { game: Game; board: Board; visible: boolean; onread: () => void } = $props();
  const MAX = 500;
  let messages = $state<WallMessage[]>([]);
  // half a message is still there after a look at another tab
  const gid = untrack(() => game.id);
  let text = $state(unsent('message', gid) ?? '');
  $effect(() => keepUnsent('message', gid, text || null));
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

  const asking = newestOnly();
  async function load() {
    const arrived = asking();
    try {
      const fresh = await api<WallMessage[]>(`/games/${game.id}/messages?limit=200`);
      if (!arrived()) return;
      messages = withLoaded(messages, fresh);
      if (following) toNewest();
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
    if ((!text.trim() && !draft) || busy || preparing) return;
    busy = true;
    try {
      const body = draft ? { text, image: draft.base64 } : { text };
      const m = await api<WallMessage>(`/games/${game.id}/messages`, { method: 'POST', body });
      messages = withSent(messages, m);
      text = '';
      draft = null;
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
  /** a picture to send with the message (#253): pasted into the box or chosen with its button */
  let draft = $state<PreparedImage | null>(null);
  let preparing = $state(false);
  async function attach(file: File) {
    if (!looksLikeImage(file)) return toast(t('wall.image_not_image'), 'error');
    preparing = true;
    try {
      draft = await prepareImage(file);
    } catch {
      toast(t('wall.image_failed'), 'error');
    } finally {
      preparing = false;
    }
    field?.focus();
  }
  function paste(e: ClipboardEvent) {
    const file = imageFromClipboard(e.clipboardData?.items);
    if (!file) return;
    e.preventDefault();
    attach(file);
  }
  /** reporting someone else's message (#130); the administration (a spectator) never gets here */
  let reporting = $state<WallMessage | null>(null);
  const canReport = (m: WallMessage) => !m.mine && !m.deleted && !game.spectator;
  /** Intro sends and Mayús+Intro starts a new line, as in any chat (the button sends too) */
  function keydown(e: KeyboardEvent) {
    if (e.key !== 'Enter' || e.isComposing || e.defaultPrevented) return; // the @ list took it (#217)
    if (!e.shiftKey) {
      e.preventDefault();
      (e.currentTarget as HTMLTextAreaElement).form?.requestSubmit();
    }
  }
  /** the box to write, from Ajustes; it grows with the text, up to a few lines */
  const box = $derived(ui.chat_box ?? 'bar');
  let field: HTMLTextAreaElement | undefined = $state();
  /** the list to mention someone (#217): open, and the option the arrows are on */
  let mentioning = $state(false);
  let mentionActive = $state<string | undefined>();
  /** the keyboard help only where there is a keyboard to speak of: a fine pointer with hover (#266);
   * on a phone or a tablet you send with the button */
  const KEYS_QUERY = '(hover: hover) and (pointer: fine)';
  let keyboard = $state(typeof matchMedia === 'function' && matchMedia(KEYS_QUERY).matches);
  $effect(() => {
    const mq = matchMedia(KEYS_QUERY);
    const change = () => (keyboard = mq.matches);
    mq.addEventListener('change', change);
    return () => mq.removeEventListener('change', change);
  });
  function grow() {
    if (!field) return;
    field.style.height = 'auto';
    field.style.height = `${field.scrollHeight}px`;
  }
  $effect(() => {
    if (text === '') queueMicrotask(grow);
  });
  /** newest on top (Ajustes): the list is shown upside down and the box to write goes above it */
  const newFirst = $derived(ui.chat_order === 'new_first');
  const shown = $derived(newFirst ? [...messages].reverse() : messages);
  /** looking at the newest messages: the list follows them. Reading older ones it stays where it is,
   * until you write something yourself (#343) */
  let following = true;
  function scrolled() {
    if (list) following = newFirst ? list.scrollTop < 40 : list.scrollHeight - list.scrollTop - list.clientHeight < 40;
  }
  /** to the newest message, once it is on the page: the bottom of the list, or its top */
  async function toNewest() {
    following = true;
    await tick();
    list?.scrollTo({ top: newFirst ? 0 : list.scrollHeight });
  }
  // the list changes size by itself (the keyboard of a phone, the box to write growing) and says nothing
  $effect(() => {
    if (!list) return;
    const watch = new ResizeObserver(() => following && toNewest());
    watch.observe(list);
    return () => watch.disconnect();
  });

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
    {@const mine = game.participants.find((p) => p.is_me)}
    <!-- two boxes to choose in Ajustes: a tray stuck to the foot of the chat, or a card with its header -->
    <form onsubmit={send} class="compose" class:bar={box === 'bar'} class:cardbox={box === 'card'}>
      {#if box === 'card'}<span class="head" aria-hidden="true"><Icon name="chat" size="1em" /> {t('wall.card_head')}</span>{/if}
      <label for="wall-text" class="hidden-label">{t('wall.write')}</label>
      <div class="row">
        {#if box === 'bar' && mine}<span class="me" aria-hidden="true"><Piece piece={mine.piece} color={mine.color} size={26} /></span>{/if}
        <span class="field">
          <textarea id="wall-text" bind:this={field} rows={box === 'bar' ? 1 : 2} maxlength={MAX} bind:value={text} onkeydown={keydown} oninput={grow} onpaste={paste}
            aria-describedby="wall-help" placeholder={t('wall.placeholder')}
            role="combobox" aria-autocomplete="list" aria-expanded={mentioning} aria-controls={mentioning ? 'wall-mentions' : undefined}
            aria-activedescendant={mentionActive}></textarea>
          {#if box === 'bar' && MAX - text.length < 100}<span class="left" aria-hidden="true">{MAX - text.length}</span>{/if}
        </span>
        <ChatImagePicker part="button" {draft} {preparing} disabled={busy} onpick={attach} onremove={() => (draft = null)} />
        <button type="submit" class="send" disabled={busy || preparing || (!text.trim() && !draft)}><span class="send-label">{t('wall.send')}</span> <Icon name="send" /></button>
      </div>
      <MentionPicker {field} people={game.participants} id="wall-mentions" below={newFirst} bind:open={mentioning} bind:active={mentionActive} />
      {#if draft || preparing}
        <div class="attached"><ChatImagePicker part="preview" {draft} {preparing} onpick={attach} onremove={() => { draft = null; field?.focus(); }} /></div>
      {/if}
      <span id="wall-help" class="muted help">{t('wall.help', { n: MAX - text.length })}{#if keyboard}<span class="keys">{` ${t(mentioning ? 'wall.keys_mention' : 'wall.keys')}`}</span>{/if}</span>
    </form>
  {/if}
{/snippet}

<div class="card wall" class:new-first={newFirst}>
  {#if newFirst}{@render composer()}{/if}
  {#if messages.length === 0}
    <p class="muted">{t('wall.empty')}</p>
  {:else}
    <!-- a picture makes its message grow when it loads -->
    <ol bind:this={list} aria-label={t('wall.title')} onscroll={scrolled} onloadcapture={() => following && toNewest()}>
      {#each shown as m (m.id)}
        {@const who = author(m.author)}
        <li class:mine={m.mine}>
          <span class="meta small">
            {#if who}<span class="piece"><Piece piece={who.piece} color={who.color} size={26} /></span>{/if}
            <strong title={who?.name}>{who?.name ?? '—'}</strong>
            <time class="muted" datetime={m.created_at}>{formatDateTime(m.created_at)}</time>
            {#if m.mine && !m.deleted}<button class="quiet danger small" onclick={() => remove(m)}><Icon name="bin" /> <span class="act">{t('wall.delete')}</span></button>{/if}
            {#if canReport(m)}
              <button type="button" class="quiet small report" onclick={() => (reporting = m)}
                aria-label={t('wall.report_named', { name: who?.name ?? '—' })}><Icon name="flag" /> <span class="act">{t('wall.report')}</span></button>
            {/if}
          </span>
          {#if m.hidden}
            <p class="muted small hidden-msg"><em>{t('wall.hidden')}</em></p>
          {:else if m.deleted}
            <p class="muted small"><em>{t('wall.deleted')}</em></p>
          {:else}
            {#if m.text}<p class="text"><ChatText text={m.text ?? ''} {board} people={game.participants} mine={m.mine} chips={withChips} /></p>{/if}
            {#if m.image}<ChatImage src={`/games/${game.id}/messages/${m.id}/image`} name={who?.name ?? '—'} width={m.image.width} height={m.image.height} expired={m.image.expired} />{/if}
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
    target={{ kind: 'wall_message', id: reporting.id, name: who?.name ?? '—',
      excerpt: reporting.text || (reporting.image ? t('wall.image_alt', { name: who?.name ?? '—' }) : null),
      block: who?.username ? { nick: who.username } : null }}
    onclose={() => (reporting = null)}
    ondone={({ blocked }) => blocked && load()} />
{/if}

<style>
  /* a column: the messages take the room left and scroll on their own, the box to write stays in view.
     The game screen gives the card a height (--wall-list-max: none) so it fits the screen (#chat scroll). */
  .wall { display: flex; flex-direction: column; gap: 12px; }
  ol { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: minmax(0, 1fr); align-content: start; gap: 10px; flex: 1 1 auto; min-height: 0;
    max-height: var(--wall-list-max, 52dvh); overflow: auto; overscroll-behavior: contain; container-type: inline-size; }
  .wall > p { flex: 1 1 auto; }
  li { position: relative; padding: 8px 10px; border-radius: var(--radius-sm); background: var(--surface-2); }
  li.mine { border-left: 4px solid var(--accent); }
  /* the same in every message, however long the name: the piece, the name over the date, and the button in a
     column of its own (in one line that wraps, the button went down and left a hole over the text) */
  .meta { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; column-gap: 8px; align-items: center; line-height: 1.3; }
  .meta .piece { grid-area: 1 / 1 / 3; display: inline-flex; }
  .meta strong { grid-area: 1 / 2; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .meta time { grid-area: 2 / 2; }
  .meta button { grid-area: 1 / 3 / 3; }
  /* very narrow, or with big letters: the button keeps its icon, and the date its line (its name is still read out) */
  @container (max-width: 18rem) {
    .meta button { padding-inline: 10px; }
    .act { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  }
  /* reporting is there when you look for it: on hover or focus, and always where there is no hover */
  .report { opacity: 0; transition: opacity 0.15s; }
  li:hover .report, li:focus-within .report, .report:focus-visible { opacity: 1; }
  @media (hover: none) { .report { opacity: 1; } }
  .hidden-msg em { font-style: italic; }
  li > p { margin: 6px 0 0; }
  .text { white-space: pre-wrap; overflow-wrap: anywhere; }
  /* a square with a long name takes two lines rather than going out of the message */
  .text :global(.chip) { max-width: 100%; white-space: normal; text-align: left; }
  .compose { position: relative; display: grid; gap: 6px; flex-shrink: 0; }
  .hidden-label { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  .row { display: flex; gap: 8px; align-items: center; }
  .field { flex: 1; min-width: 0; display: flex; align-items: flex-end; }
  textarea { flex: 1; min-width: 0; resize: none; border: 0; background: transparent; padding: 6px 4px; max-height: 8.5em; box-shadow: none; }
  /* the whole box shows the focus, so the field inside does not repeat it */
  textarea:focus-visible { outline: none; }
  .send { margin: 0; flex-shrink: 0; display: inline-flex; align-items: center; gap: 6px; }
  .left { font-size: 0.8rem; color: var(--muted); padding: 8px 4px; }
  /* Barra: a tray stuck to the foot of the chat */
  .bar { margin: 0 -16px -16px; padding: 10px 12px 12px; background: var(--surface-2); border-top: 2px solid var(--board-line, var(--line));
    border-radius: 0 0 var(--radius) var(--radius); }
  .new-first .bar { margin: -16px -16px 0; border-top: 0; border-bottom: 2px solid var(--board-line, var(--line)); border-radius: var(--radius) var(--radius) 0 0; }
  .bar .field { background: var(--surface); border: 2px solid var(--board-line, var(--line)); border-radius: 10px; padding: 2px 4px 2px 8px; }
  .bar .field:focus-within { outline: 3px solid var(--focus); outline-offset: 2px; }
  .me { display: inline-flex; flex: none; }
  /* Carta: like a Suerte card, with its header and the button inside */
  .cardbox { background: var(--surface); border: 2px solid var(--board-line, var(--line)); border-radius: 10px; box-shadow: 3px 3px 0 var(--board-line, var(--line)); gap: 0; }
  .cardbox:focus-within { outline: 3px solid var(--focus); outline-offset: 2px; }
  .cardbox .head { display: flex; align-items: center; gap: 8px; background: var(--accent); color: var(--accent-ink); padding: 6px 12px; border-radius: 7px 7px 0 0;
    font-family: var(--f-label, var(--f-heading)); font-weight: 600; font-size: 0.85rem; letter-spacing: 0.04em; text-transform: uppercase; }
  .cardbox .row { align-items: flex-end; padding: 8px 10px 10px 12px; }
  .cardbox textarea { min-height: 52px; }
  .cardbox .help { padding: 0 12px 8px; }
  .cardbox .attached { padding: 0 12px 8px; }
  /* on a phone: the card puts its button under the text, the bar keeps only the round button with its icon */
  @media (max-width: 480px) {
    .cardbox .row { flex-wrap: wrap; }
    .cardbox .field { flex-basis: 100%; }
    .cardbox .send { margin-left: auto; }
    .compose.bar .send { width: 44px; min-height: 44px; padding: 0; border-radius: 50%; justify-content: center; }
    .bar .send-label { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  }
  .help { font-size: 0.75rem; line-height: 1.3; }
</style>
