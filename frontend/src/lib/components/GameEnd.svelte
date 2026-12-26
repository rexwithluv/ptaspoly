<script lang="ts">
  /*
   * How a finished game ended (v3): the podium, everybody else's place, and where to go next.
   * The server works the places out (`standings`), so it is there for games of any age.
   */
  import { base } from '$app/paths';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { ptas } from '$lib/money';
  import type { Game } from '$lib/types';
  import BotBadge from './BotBadge.svelte';
  import Piece from './Piece.svelte';
  import Podium from './Podium.svelte';

  let { game, title, stats, onrematch }: {
    game: Game; title: string;
    /** where the numbers of the game are */
    stats: string;
    /** not for somebody only looking (the administration) */
    onrematch?: () => void;
  } = $props();

  const rows = $derived((game.standings?.rows ?? []).flatMap((r) => {
    const p = game.participants.find((x) => x.id === r.participant_id);
    return p ? [{ ...r, p }] : [];
  }));
  const how = $derived(game.standings?.reason ? t(`end.${game.standings.reason}`) : '');
</script>

<section class="card end" aria-labelledby="h-end">
  <h2 id="h-end"><Icon name="trophy" size="26px" />{title}</h2>
  {#if game.standings}
    <p class="small muted">{how}{how ? ' · ' : ''}{t('game.round', { n: game.standings.round })}</p>
    <Podium {rows} colors={game.participants.map((p) => p.color)} stage={game.board?.voice === 'boyberry'} />
    {#if rows.length > 3}
      <ol class="rows" start="4">
        {#each rows.slice(3) as r (r.participant_id)}
          <li class:me={r.p.is_me}>
            <span class="place num">{r.place}</span>
            <Piece piece={r.p.piece} color={r.p.color} size={30} />
            <span class="who"><span class="name">{r.p.name}{#if r.p.is_me}{` (${t('common.you')})`}{/if}</span>{#if r.p.is_bot}<BotBadge />{/if}</span>
            {#if r.out}<span class="badge">{t(r.out === 'resigned' ? 'game.left' : 'game.bankrupt')}</span>{:else}<b class="num">{ptas(r.worth)}</b>{/if}
          </li>
        {/each}
      </ol>
    {/if}
    <p class="small muted">{t('end.worth')}</p>
  {/if}
  <div class="go">
    {#if onrematch}<button onclick={onrematch}>{t('game.rematch')}</button>{/if}
    <a class="btn secondary" href={stats}><Icon name="spark" />{t('gs.short')}</a>
    {#if onrematch}<a class="btn secondary" href="{base}/games"><Icon name="back" />{t('nav.games')}</a>{/if}
  </div>
</section>

<style>
  .end { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; border-color: var(--accent); }
  h2 { display: flex; align-items: center; gap: 10px; margin: 0; }
  p { margin: 0; }
  .rows { list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; }
  .rows li { display: flex; align-items: center; gap: 10px; padding: 7px 10px; border: 1.5px solid transparent; border-radius: var(--radius-sm); }
  .rows li + li:not(.me) { border-top-color: var(--line); border-radius: 0; }
  li.me { border-color: var(--accent); }
  .place { min-width: 1.4em; text-align: center; font-weight: 800; font-size: 1.15em; }
  .who { flex: 1; min-width: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 2px 8px; }
  .name { font-weight: 700; overflow-wrap: anywhere; }
  .rows b { white-space: nowrap; }
  .go { display: flex; flex-wrap: wrap; gap: 8px; }
  .go > * { margin: 0; flex: 1 1 auto; justify-content: center; }
  .go > button:first-child { flex-basis: 100%; }
</style>
