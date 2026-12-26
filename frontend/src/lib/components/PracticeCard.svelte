<script lang="ts">
  /* «Aprende jugando» (v3): the way into the practice game, or back to the one under way.
     In the welcome it can be put off (`onlater`); at home and in the manual it just waits there,
     `quiet` once put off. */
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { api, ApiError } from '$lib/api';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { session } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';
  import type { Game } from '$lib/types';
  import Piece from './Piece.svelte';

  let { going = null, onlater, quiet = false }: { going?: string | null; onlater?: () => void; quiet?: boolean } = $props();
  let busy = $state(false);

  async function start() {
    if (busy) return;
    busy = true;
    try {
      const g = await api<Game>('/games/practice', { method: 'POST' });
      // whoever is already playing does not need the welcome any more
      try { localStorage.setItem('ptaspoly.onboarding', 'done'); } catch { /* ignore */ }
      await goto(`${base}/games/${g.id}`);
    } catch (err) {
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
    } finally {
      busy = false;
    }
  }
</script>

<section class="card practice" class:quiet aria-labelledby="h-practice">
  <h2 id="h-practice"><Icon name="dice" size="26px" />{t(going ? 'practice.going' : 'practice.title')}</h2>
  {#if onlater}
    <!-- who sits at the table: you with your token, and two bots -->
    <ul aria-hidden="true">
      <li><Piece piece={session.me?.piece ?? 'octopus'} color={session.me?.avatar_color ?? '#0072b2'} size={44} /><strong>{t('practice.you')}</strong></li>
      {#each [['granary', '#d55e00'], ['scallop', '#009e73']] as [piece, color] (piece)}
        <li><Piece {piece} {color} size={44} /><strong>{t('practice.bot')}</strong></li>
      {/each}
    </ul>
  {/if}
  <p>{t(going ? 'practice.going_text' : 'practice.text')}</p>
  {#if !going}<p class="muted small">{t('practice.small')}</p>{/if}
  <div class="buttons">
    {#if going}<a class="btn" href="{base}/games/{going}">{t('practice.go_on')}</a>
    {:else}<button class:secondary={quiet} disabled={busy} onclick={start}>{t('practice.play')}</button>{/if}
    {#if onlater}<button class="secondary" onclick={onlater}>{t('practice.later')}</button>{/if}
  </div>
</section>

<style>
  .practice { display: grid; gap: 10px; border-color: var(--accent); }
  .practice.quiet { border-color: var(--line); }
  h2 { display: flex; align-items: center; gap: 10px; margin: 0; font-size: 1.2rem; }
  h2 :global(svg) { flex: none; }
  p { margin: 0; }
  ul { list-style: none; margin: 0; padding: 0; display: flex; justify-content: center; gap: 22px; }
  li { display: grid; justify-items: center; gap: 6px; }
  .buttons { display: grid; gap: 10px; }
  .buttons > * { margin: 0; justify-content: center; text-align: center; }
</style>
