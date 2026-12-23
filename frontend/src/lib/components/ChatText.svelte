<script lang="ts">
  import { t } from '$lib/i18n/index.svelte';
  import { splitMentions } from '$lib/mentions';
  import type { Board, Participant } from '$lib/types';
  import RichText from './RichText.svelte';

  /**
   * A chat message: plain text (Svelte escapes it) where each "@nick" of someone of the game is a
   * flat tag (#217) and the rest goes through `chips` ("#Teis" → square chip). A mention of you
   * has a frame of its own, not only a colour, and says «te menciona» to screen readers.
   */
  let { text, board, people, mine = false, chips }: {
    text: string;
    board: Board;
    people: Participant[];
    /** your own message: mentioning yourself there is not news for you */
    mine?: boolean;
    chips: (raw: string) => string;
  } = $props();
  const parts = $derived(splitMentions(text, people));
</script>

{#each parts as part, i (i)}{#if 'nick' in part}{@const you = part.who.is_me && !mine}<span class="mention" class:you
      >@{part.nick}{#if you}<span class="sr">{`, ${t('wall.mentions_you')}`}</span>{/if}</span
    >{:else}<RichText text={chips(part.text)} {board} />{/if}{/each}

<style>
  /* a flat tag with the theme's corners, not a pill */
  .mention { display: inline; padding: 0 4px; border-radius: var(--radius-sm); background: var(--surface);
    border: 1px solid var(--board-line, var(--line)); font-weight: 600; white-space: nowrap; box-decoration-break: clone; }
  /* you: a thick frame in the accent colour and a bar on the left, so it does not depend on the colour */
  .mention.you { border: 2px solid var(--accent); border-left-width: 5px; }
  .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
