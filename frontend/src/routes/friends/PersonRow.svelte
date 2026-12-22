<script lang="ts">
  /* One person in the Friends lists (#26): token, name, @nick · pronouns (or a note), and their buttons. */
  import type { Snippet } from 'svelte';
  import Piece from '$lib/components/Piece.svelte';
  import type { Person } from '$lib/friends.svelte';

  let { person, note = '', children }: { person: Person; note?: string; children?: Snippet } = $props();
  const sub = $derived([person.username ? `@${person.username}` : '', person.pronouns ?? '', note].filter(Boolean).join(' · '));
</script>

<li class="person">
  <span class="who">
    <span aria-hidden="true" class="token"><Piece piece={person.piece} color={person.color} size={34} /></span>
    <span class="names"><strong>{person.name}</strong>{#if sub}<span class="sub">{sub}</span>{/if}</span>
  </span>
  {#if children}<span class="actions">{@render children()}</span>{/if}
</li>

<style>
  .person { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 10px; padding: 10px 0; border-top: 1px solid var(--line); }
  .person:first-child { border-top: 0; padding-top: 4px; }
  .who { display: flex; align-items: center; gap: 10px; min-width: 0; flex: 1 1 12em; }
  .token { display: inline-flex; flex: none; }
  .names { display: grid; min-width: 0; }
  .names strong, .sub { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sub { color: var(--muted); font-size: 0.85rem; }
  .actions { display: flex; flex-wrap: wrap; align-items: center; justify-content: flex-end; gap: 6px; margin-left: auto; position: relative; }
</style>
