<script lang="ts">
  import { t } from '$lib/i18n/index.svelte';
  import { insertMention, mentionCandidates, mentionQuery } from '$lib/mentions';
  import type { Participant } from '$lib/types';
  import Piece from './Piece.svelte';

  /**
   * The list to mention someone in the chat (#217): it opens when "@" is written in the box and
   * shows the people of the game, filtered by what follows. The box is the combobox (it gets
   * `role="combobox"`, `aria-expanded`, `aria-controls` and `aria-activedescendant` from the two
   * bindable values here) and this is its listbox: the focus never leaves the box.
   * Arrows move, Intro or Tab choose, Escape closes; a tap chooses too. While the list is open,
   * Intro chooses instead of sending (the box's own keydown sees `defaultPrevented`).
   */
  let {
    field,
    people,
    id,
    below = false,
    open = $bindable(false),
    active = $bindable<string | undefined>(undefined)
  }: {
    field: HTMLTextAreaElement | undefined;
    people: Participant[];
    id: string;
    /** the box is above the messages (newest first): the list opens under it */
    below?: boolean;
    open?: boolean;
    active?: string;
  } = $props();

  let query = $state<{ start: number; query: string } | null>(null);
  let index = $state(0);
  /** where the @ was when Escape closed the list: it stays closed for that @ */
  let dismissed = -1;
  const options = $derived(query ? mentionCandidates(people, query.query) : []);
  const optionId = (p: Participant) => `${id}-${p.id}`;

  $effect(() => {
    open = options.length > 0;
    if (index >= options.length) index = 0;
    active = open ? optionId(options[index]) : undefined;
  });

  function look() {
    if (!field || field.selectionStart !== field.selectionEnd || document.activeElement !== field) {
      query = null;
      return;
    }
    const q = mentionQuery(field.value, field.selectionStart);
    if (q && q.start === dismissed) {
      query = null;
      return;
    }
    if (!q) dismissed = -1;
    if (q?.start !== query?.start || q?.query !== query?.query) index = 0;
    query = q;
  }

  function choose(p: Participant) {
    if (!field || !query || !p.username) return;
    const caret = field.selectionStart;
    const next = insertMention(field.value, query.start, caret, p.username);
    field.value = next.text;
    field.setSelectionRange(next.caret, next.caret);
    query = null;
    // the box's own binding and its growing follow the new text
    field.dispatchEvent(new Event('input', { bubbles: true }));
    field.focus();
  }

  /*
   * A finger chooses when it is lifted. A phone takes the focus (and its keyboard) away between the
   * touch and the click, and with the focus gone the list closes before the click gets to it (#383):
   * taking the touch for ourselves, none of that happens. A finger that moves is scrolling the list.
   */
  let from: { x: number; y: number } | null = null;
  const touchstart = (e: TouchEvent) => (from = { x: e.touches[0].clientX, y: e.touches[0].clientY });
  function touchend(e: TouchEvent, p: Participant) {
    const at = e.changedTouches[0];
    const still = from !== null && Math.hypot(at.clientX - from.x, at.clientY - from.y) < 10;
    from = null;
    if (!still || !e.cancelable) return;
    e.preventDefault();
    choose(p);
  }

  function keydown(e: KeyboardEvent) {
    if (!open || e.isComposing) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      index = (index + (e.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length;
    } else if ((e.key === 'Enter' && !e.shiftKey) || e.key === 'Tab') {
      choose(options[index]);
    } else if (e.key === 'Escape') {
      dismissed = query?.start ?? -1;
      query = null;
      e.stopPropagation(); // only the list closes, not a sheet around it
    } else return;
    e.preventDefault();
  }

  $effect(() => {
    const el = field;
    if (!el) return;
    const later = () => queueMicrotask(look);
    const blur = () => (query = null);
    // capture: before the box's own keydown, which sends on Intro
    el.addEventListener('keydown', keydown, true);
    el.addEventListener('input', look);
    el.addEventListener('keyup', later);
    el.addEventListener('click', later);
    el.addEventListener('focus', later);
    el.addEventListener('blur', blur);
    return () => {
      el.removeEventListener('keydown', keydown, true);
      el.removeEventListener('input', look);
      el.removeEventListener('keyup', later);
      el.removeEventListener('click', later);
      el.removeEventListener('focus', later);
      el.removeEventListener('blur', blur);
    };
  });
</script>

{#if open}
  <!-- the focus stays in the box: a tap must not take it away before choosing -->
  <ul {id} role="listbox" class="mentions" class:below aria-label={t('wall.mention_list')}>
    {#each options as p, i (p.id)}
      <!-- the keys are the box's (aria-activedescendant): the options take only taps and clicks -->
      <!-- svelte-ignore a11y_click_events_have_key_events -->
      <li id={optionId(p)} role="option" aria-selected={i === index} class:active={i === index}
        onmousedown={(e) => e.preventDefault()} onclick={() => choose(p)} ontouchstart={touchstart} ontouchend={(e) => touchend(e, p)}
        onpointerenter={(e) => { if (e.pointerType === 'mouse') index = i; }}>
        <span class="piece" aria-hidden="true"><Piece piece={p.piece} color={p.color} size={24} /></span>
        <span class="name">{p.name}</span>
        <span class="nick">@{p.username}</span>
      </li>
    {/each}
  </ul>
{/if}

<style>
  .mentions { position: absolute; left: 0; right: 0; bottom: 100%; z-index: 5; margin: 0 0 6px; padding: 4px; list-style: none;
    max-height: 13.5em; overflow: auto; background: var(--surface); color: var(--text);
    border: 2px solid var(--board-line, var(--line)); border-radius: var(--radius-sm); box-shadow: 3px 3px 0 var(--board-line, var(--line)); }
  .mentions.below { bottom: auto; top: 100%; margin: 6px 0 0; }
  li { display: flex; align-items: center; gap: 8px; min-height: 44px; padding: 4px 8px; border-radius: var(--radius-sm); cursor: pointer;
    border: 2px solid transparent; }
  /* the chosen one: a frame and a mark, not only a colour */
  li.active { background: var(--surface-2); border-color: var(--accent); }
  li.active .name { text-decoration: underline; text-underline-offset: 3px; }
  .piece { display: inline-flex; flex: none; }
  .name { font-weight: 600; overflow-wrap: anywhere; }
  .nick { color: var(--muted); margin-left: auto; font-size: 0.9rem; }
</style>
