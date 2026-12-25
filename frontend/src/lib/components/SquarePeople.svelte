<script lang="ts">
  import { t } from '$lib/i18n/index.svelte';
  import type { Participant } from '$lib/types';
  import Piece from './Piece.svelte';

  /** Who is on a square, with their token: «Ahora aquí», or in the jail those inside and those passing by. */
  let { title, people, me = null, none = null }: {
    title: string; people: { who: Participant; note?: string }[]; me?: string | null;
    /** what to say when there is nobody; without it, the whole list is left out */
    none?: string | null;
  } = $props();
</script>

{#if people.length || none}
  <section class="people">
    <h3>{title}</h3>
    {#if people.length}
      <ul>
        {#each people as { who, note } (who.engine_id)}
          <li><Piece piece={who.piece} color={who.color} size={26} /><span class="name">{who.engine_id === me ? t('practice.you') : who.name}</span>{#if note}<span class="muted small">{note}</span>{/if}</li>
        {/each}
      </ul>
    {:else}<p class="muted small">{none}</p>{/if}
  </section>
{/if}

<style>
  .people { display: grid; gap: 6px; padding: 10px; border: 1px solid var(--line); border-radius: var(--radius-sm, 6px); background: var(--surface-2); }
  h3, p { margin: 0; }
  h3 { font-size: 0.95rem; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
  li { display: flex; align-items: center; gap: 8px; }
  .name { flex: 1; min-width: 0; font-weight: 800; overflow-wrap: anywhere; }
</style>
