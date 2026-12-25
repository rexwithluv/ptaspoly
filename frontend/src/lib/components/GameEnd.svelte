<script lang="ts">
  /*
   * How a finished game ended (v3): everybody's place and what they had left, and where to go next.
   * The server works the places out (`standings`), so it is there for games of any age.
   */
  import { base } from '$app/paths';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { ptas } from '$lib/money';
  import type { Game } from '$lib/types';
  import BotBadge from './BotBadge.svelte';
  import Piece from './Piece.svelte';

  let { game, title, look = 'list', onrematch, onhistory }: {
    game: Game; title: string; look?: 'list' | 'podium';
    /** not for somebody only looking (the administration) */
    onrematch?: () => void;
    onhistory?: () => void;
  } = $props();

  const rows = $derived((game.standings?.rows ?? []).flatMap((r) => {
    const p = game.participants.find((x) => x.id === r.participant_id);
    return p ? [{ ...r, p }] : [];
  }));
  const how = $derived(game.standings?.reason ? t(`end.${game.standings.reason}`) : '');
  /** the first three, as they stand on a podium: second, first, third */
  const podium = $derived(look === 'podium' && rows.length > 2 ? [rows[1], rows[0], rows[2]] : []);
  const list = $derived(podium.length ? rows.slice(3) : rows);
</script>

{#snippet who(r: (typeof rows)[number])}
  <span class="name">{r.p.name}{#if r.p.is_me}{` (${t('common.you')})`}{/if}</span>
{/snippet}
{#snippet left(r: (typeof rows)[number])}
  {#if r.out}<span class="badge">{t(r.out === 'resigned' ? 'game.left' : 'game.bankrupt')}</span>{:else}<b class="num">{ptas(r.worth)}</b>{/if}
{/snippet}

<section class="card end" aria-labelledby="h-end">
  <h2 id="h-end"><Icon name="trophy" size="26px" />{title}</h2>
  {#if game.standings}
    <p class="small muted">{how}{how ? ' · ' : ''}{t('game.round', { n: game.standings.round })}</p>
    {#if podium.length}
      <ol class="podium">
        {#each podium as r (r.participant_id)}
          <li class="p{r.place}" class:me={r.p.is_me}>
            <Piece piece={r.p.piece} color={r.p.color} size={r.place === 1 ? 52 : 40} />
            {@render who(r)}
            {@render left(r)}
            <span class="step num" aria-hidden="true">{r.place}</span>
          </li>
        {/each}
      </ol>
    {/if}
    <ol class="rows">
      {#each list as r (r.participant_id)}
        <li class:me={r.p.is_me} class:first={r.place === 1}>
          <span class="place num">{r.place}</span>
          <Piece piece={r.p.piece} color={r.p.color} size={30} />
          <span class="who">{@render who(r)}{#if r.p.is_bot}<BotBadge />{/if}</span>
          {@render left(r)}
        </li>
      {/each}
    </ol>
    <p class="small muted">{t('end.worth')}</p>
  {/if}
  <div class="go">
    {#if onrematch}<button onclick={onrematch}>{t('game.rematch')}</button>{/if}
    {#if onhistory}<button class="secondary" onclick={onhistory}><Icon name="list" />{t('game.history')}</button>{/if}
    {#if onrematch}<a class="btn secondary" href="{base}/games"><Icon name="back" />{t('nav.games')}</a>{/if}
  </div>
</section>

<style>
  .end { display: grid; gap: 10px; border-color: var(--accent); }
  h2 { display: flex; align-items: center; gap: 10px; margin: 0; }
  p { margin: 0; }
  ol { list-style: none; margin: 0; padding: 0; }
  .rows { display: grid; gap: 4px; }
  .rows li { display: flex; align-items: center; gap: 10px; padding: 7px 10px; border: 1.5px solid transparent; border-radius: var(--radius-sm); }
  .rows li + li:not(.me):not(.first) { border-top-color: var(--line); border-radius: 0; }
  .rows li.first { background: var(--surface-2); font-size: 1.08em; }
  li.me { border-color: var(--accent) !important; border-radius: var(--radius-sm) !important; }
  .place { min-width: 1.4em; text-align: center; font-weight: 800; font-size: 1.15em; }
  .who { flex: 1; min-width: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 2px 8px; }
  .name { font-weight: 700; overflow-wrap: anywhere; }
  .rows b { white-space: nowrap; }
  .podium { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; align-items: end; }
  .podium li { display: grid; justify-items: center; gap: 3px; text-align: center; border: 0; }
  .step { width: 100%; box-sizing: border-box; display: grid; place-items: center; background: var(--surface-2); border: 1.5px solid var(--control);
    border-bottom-width: 3px; border-radius: var(--radius-sm) var(--radius-sm) 0 0; font-weight: 800; font-size: 1.5rem; height: 44px; }
  .p1 .step { height: 84px; background: var(--accent); color: var(--accent-ink); font-size: 2.1rem; }
  .p2 .step { height: 60px; }
  .go { display: flex; flex-wrap: wrap; gap: 8px; }
  .go > * { margin: 0; flex: 1 1 auto; justify-content: center; }
  .go > button:first-child { flex-basis: 100%; }
</style>
