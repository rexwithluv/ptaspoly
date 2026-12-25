<script lang="ts">
  /* Who someone is, at the top of a profile (v3): cover, token (in its frame), name, title, @nick · pronouns · since when, and their phrase. */
  import type { Snippet } from 'svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { sinceText, type Cover } from '$lib/profile';
  import PieceFrame from './PieceFrame.svelte';
  import ProfileCover from './ProfileCover.svelte';

  type Who = { name: string; piece: string; color: string; username: string | null; pronouns: string | null; motto: string | null; cover: Cover; since?: string; frame?: string | null; title?: string | null; address?: 'f' | 'm' | 'n' };
  let { who, title = true, small = false, children }: { who: Who; title?: boolean; small?: boolean; children?: Snippet } = $props();
  const sub = $derived([who.username ? `@${who.username}` : '', who.pronouns ?? '', who.since ? sinceText(who.since) : ''].filter(Boolean).join(' · '));
</script>

<div class="head" class:small>
  <ProfileCover cover={who.cover} color={who.color} height={small ? 96 : 130} />
  <div class="body">
    <div class="token" class:framed={who.frame} aria-hidden="true"><PieceFrame frame={who.frame ?? null} piece={who.piece} color={who.color} size={(small ? 80 : 104) + (who.frame ? 14 : 0)} /></div>
    <div class="who">
      <svelte:element this={title ? 'h1' : 'p'} class="name">{who.name}</svelte:element>
      {#if who.title}<p class="title">{t(`title.${who.title}`, { g: who.address })}</p>{/if}
      {#if sub}<p class="muted">{sub}</p>{/if}
      {#if who.motto}<p class="motto">«{who.motto}»</p>{/if}
    </div>
    {#if children}<div class="actions">{@render children()}</div>{/if}
  </div>
</div>

<style>
  .body { display: grid; gap: 4px 20px; padding: 0 18px 18px; }
  .token { width: fit-content; margin-top: -66px; padding: 5px; border-radius: 50%; background: var(--surface); box-shadow: 0 0 0 2px var(--text); line-height: 0; position: relative; }
  /* the frame is the rim: only a hair of paper around it */
  .token.framed { padding: 0; box-shadow: none; }
  .small .token { margin-top: -52px; }
  .who { min-width: 0; }
  .name { margin: 6px 0 0; font-family: var(--f-display); font-weight: var(--display-weight); font-size: 2rem; line-height: 1.15; overflow-wrap: anywhere; }
  .small .name { font-size: 1.6rem; }
  .who p { margin: 2px 0 0; }
  .title { color: var(--accent); font-style: italic; font-weight: 700; font-size: 1.1rem; }
  .muted { overflow-wrap: anywhere; }
  .who .motto { font-style: italic; margin-top: 8px; font-size: 1.08rem; overflow-wrap: anywhere; }
  .actions { display: flex; gap: 10px; margin-top: 12px; align-items: stretch; }
  @media (min-width: 900px) {
    .head:not(.small) .body { grid-template-columns: auto minmax(0, 1fr) auto; align-items: start; }
    .head:not(.small) .actions { align-self: center; margin-top: 14px; }
  }
</style>
