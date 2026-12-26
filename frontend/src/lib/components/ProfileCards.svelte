<script lang="ts">
  /* What a profile tells below its head (v3): you against a friend, the numbers and the last games. */
  import { base } from '$app/paths';
  import { loc, t } from '$lib/i18n/index.svelte';
  import { groupThousands, ptas } from '$lib/money';
  import { dayText, resultText, type Hideable, type Profile, type Tally } from '$lib/profile';
  import { session } from '$lib/session.svelte';
  import { howOf, nameOf } from '$lib/achievements';
  import AlmostCard from './AlmostCard.svelte';
  import Icon from './Icon.svelte';
  import Medal from './Medal.svelte';
  import Piece from './Piece.svelte';
  import Sheet from './Sheet.svelte';
  import ShowcaseSheet from './ShowcaseSheet.svelte';

  let { data = $bindable() }: { data: Profile } = $props();
  let sheet = $state<'all' | 'choose' | null>(null);
  const m = $derived(data.medals);
  const p = $derived(data.person);
  const v = $derived(data.versus);
  const s = $derived(data.numbers);
  const ICON = { won: 'trophy', played: 'dice', bankrupt: 'broke', left: 'back' } as const;
  const LINES: (keyof Tally)[] = ['rent', 'auctions', 'ruined'];
  const hidden = (what: Hideable) => data.hidden.includes(what);
</script>

{#snippet tag(what: Hideable)}{#if hidden(what)}<span class="tag"><Icon name="shield" /> {t('profile.hidden_tag')}</span>{/if}{/snippet}

<div class="cards" class:one={!data.mine && !s && !data.recent && !m}>
  {#if !data.mine}
    <section class="card versus" aria-labelledby="h-versus">
      <h2 id="h-versus">{t('profile.versus', { name: p.name })}</h2>
      {#if v && session.me}
        <div class="score">
          <div><Piece piece={session.me.piece} color={session.me.avatar_color} size={44} ring title="" /><span class="big num">{v.you.won}</span><span class="vh">{t('profile.versus_you')}</span></div>
          <p class="muted">{t('profile.versus_wins', { n: v.finished })}</p>
          <div><Piece piece={p.piece} color={p.color} size={44} ring title="" /><span class="big num">{v.them.won}</span><span class="vh">{p.name}</span></div>
        </div>
        {#if v.you.won + v.them.won}
          <div class="bar" aria-hidden="true"><i style="flex: {v.you.won}; background: {session.me.avatar_color}"></i><i style="flex: {v.them.won}; background: {p.color}"></i></div>
        {/if}
        <table>
          <thead class="vh"><tr><th scope="col">{t('profile.versus_you')}</th><td></td><th scope="col">{p.name}</th></tr></thead>
          <tbody>
            {#each LINES as k (k)}
              <tr>
                <td class="num" class:best={v.you[k] > v.them[k]}>{groupThousands(v.you[k])}</td>
                <th scope="row">{t(`profile.versus.${k}`)}</th>
                <td class="num" class:best={v.them[k] > v.you[k]}>{groupThousands(v.them[k])}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      {:else}
        <p class="muted">{t('profile.versus_none')}</p>
      {/if}
    </section>
  {/if}

  {#if m}
    <section class="card" aria-labelledby="h-showcase">
      <div class="title">
        <h2 id="h-showcase">{t('showcase.title')}</h2>
        {#if hidden('medals')}{@render tag('medals')}{/if}
        {#if m.count && data.mine}<button type="button" class="secondary small" aria-haspopup="dialog" onclick={() => (sheet = 'choose')}>{t('showcase.change')}</button>
        {:else if m.count > m.showcase.length}<button type="button" class="secondary small" aria-haspopup="dialog" onclick={() => (sheet = 'all')}>{t('showcase.see_all', { n: m.count })}</button>{/if}
      </div>
      {#if m.count}
        <ul class="medals">
          {#each m.showcase as a, i (i)}
            <li><Medal name={a.key} state="gold" size={72} /><strong>{a.key ? nameOf(a.key) : t('ach.secret')}</strong><span class="small muted">{!a.key ? t('showcase.secret') : a.level > 1 ? t('ach.level_short', { n: a.level }) : howOf(a.key).split('. ')[0].replace(/\.$/, '')}</span></li>
          {/each}
        </ul>
      {:else}<p class="muted">{t(data.mine ? 'showcase.none.you' : 'showcase.none')}</p>{/if}
      {#if data.mine}<a class="btn secondary mine" href="{base}/achievements"><Icon name="trophy" /> {t('ach.see_mine')}{#if session.me?.to_claim}<span class="new">{session.me.to_claim}<span class="vh"> {t('ach.to_claim')}</span></span>{/if}</a>{/if}
    </section>
  {/if}
  {#if data.mine && data.almost?.length}<AlmostCard almost={data.almost} />{/if}

  {#if s}
    <section class="card" aria-labelledby="h-numbers">
      <div class="title"><h2 id="h-numbers">{t(data.mine ? 'stats.title' : 'profile.numbers')}</h2>{@render tag('numbers')}</div>
      {#if s.games.played}
        <ul class="tiles">
          <li><span class="big num">{s.games.played}</span> {t('stats.tile.played', { n: s.games.played })}</li>
          <li><span class="big num">{s.games.won}</span> {t('stats.tile.won')}</li>
          <li><span class="big num">{ptas(s.rent.total)}</span> {t('stats.tile.rent_total')}</li>
          <li><span class="big num">{s.on_time_streak}</span> {t('stats.tile.streak', { n: s.on_time_streak })}</li>
          {#if s.best_square}<li class="wide"><span class="big">{loc(s.best_square.name)}</span> {t('profile.star', { amount: s.best_square.amount })}</li>{/if}
        </ul>
        <a class="btn secondary mine" href="{base}/{data.mine ? 'profile' : `friends/${p.id}`}/numbers"><Icon name="book" /> {t('num.see')}</a>
      {:else}
        <p class="muted">{t(data.mine ? 'stats.none' : 'profile.none_yet')}</p>
      {/if}
    </section>
  {/if}

  {#if data.recent && (data.recent.length || !data.mine || hidden('games'))}
    <section class="card" aria-labelledby="h-recent">
      <div class="title"><h2 id="h-recent">{t('profile.recent')}</h2>{@render tag('games')}</div>
      {#if data.recent.length}
        <ul class="games">
          {#each data.recent as r, i (i)}
            {@const line = [resultText(r, { mine: data.mine, address: p.address }), r.finished_at ? dayText(r.finished_at) : ''].filter(Boolean).join(' · ')}
            <li>
              {#snippet inside()}
                <Icon name={ICON[r.result]} size="1.4em" />
                <span class="txt"><strong>{r.name ?? loc(r.board)}</strong><span class="small muted">{line}</span></span>
              {/snippet}
              {#if r.id}<a class="game" href="{base}/games/{r.id}">{@render inside()}<Icon name="next" /></a>{:else}<div class="game">{@render inside()}</div>{/if}
            </li>
          {/each}
        </ul>
      {:else}
        <p class="muted">{t('profile.recent_none')}</p>
      {/if}
    </section>
  {/if}
</div>

{#if m && sheet === 'all'}
  <Sheet label={t('showcase.of', { name: p.name })} onclose={() => (sheet = null)}>
    <div class="title">
      <h2>{t('showcase.of', { name: p.name })}</h2>
      <button type="button" class="plain x" aria-label={t('common.close')} onclick={() => (sheet = null)}><Icon name="close" size="1.3em" /></button>
    </div>
    <ul class="medals">
      {#each m.all as a, i (i)}<li><Medal name={a.key} size={62} /><strong>{a.key ? nameOf(a.key) : t('ach.secret')}</strong>{#if a.level > 1}<span class="small muted">{t('ach.level_short', { n: a.level })}</span>{/if}</li>{/each}
    </ul>
  </Sheet>
{:else if m && sheet === 'choose'}
  <ShowcaseSheet medals={m} onsaved={(showcase) => { if (data.medals) data.medals.showcase = showcase; }} onclose={() => (sheet = null)} />
{/if}

<style>
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  .cards { display: grid; gap: 16px; grid-template-columns: minmax(0, 1fr); align-items: start; }
  h2 { margin: 0 0 10px; }
  .title { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 4px 12px; }
  .tag { display: inline-flex; align-items: center; gap: 6px; font-size: 0.85rem; color: var(--muted); }
  .title .small { align-self: center; }
  .medals { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px 8px; margin-top: 10px; }
  .medals li { display: grid; justify-items: center; align-content: start; gap: 5px; text-align: center; line-height: 1.2; overflow-wrap: break-word; hyphens: auto; }
  .mine { display: flex; align-items: center; justify-content: center; gap: 8px; margin-top: 16px; }
  .new { padding: 0 8px; border-radius: var(--radius-tag); background: var(--accent); color: var(--accent-ink); font-size: 0.8rem; }
  .x { flex: none; width: 44px; height: 44px; margin: -8px -8px -8px 0; }
  .card > p { margin: 0; }
  .big { display: block; font-family: var(--f-display); font-size: 1.4rem; line-height: 1.2; color: var(--text); }
  ul { list-style: none; margin: 0; padding: 0; }

  .score { display: grid; grid-template-columns: 1fr 1.4fr 1fr; align-items: center; text-align: center; }
  .score > div { display: grid; justify-items: center; gap: 4px; }
  .score .big { font-size: 2.4rem; }
  .score p { margin: 0; }
  .bar { display: flex; height: 16px; margin-top: 12px; border: 1.5px solid var(--text); border-radius: var(--radius-sm); overflow: hidden; }
  .bar i + i { border-left: 1.5px solid var(--text); }
  /* nobody at one side: no divider against the edge */
  .bar i[style^='flex: 0'] { border: 0; }
  table { position: relative; width: 100%; margin-top: 12px; border-collapse: collapse; }
  tbody td, tbody th { padding: 10px 4px; border-top: 1px solid var(--line); }
  tbody th { width: 50%; font-weight: 400; color: var(--muted); text-align: center; }
  tbody td { width: 25%; text-align: center; font-size: 1.1rem; }
  .best { font-weight: 700; color: var(--good); }

  .tiles { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .tiles li { padding: 8px 10px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-2); font-size: 0.9rem; line-height: 1.3; overflow-wrap: anywhere; }
  .tiles .wide { grid-column: 1 / -1; }

  .games li + li { border-top: 1px solid var(--line); }
  .game { display: flex; align-items: center; gap: 14px; min-height: 56px; padding: 8px 0; color: var(--text); text-decoration: none; }
  a.game:hover strong { text-decoration: underline; }
  .game > :global(svg) { flex: none; }
  .txt { flex: 1; min-width: 0; display: grid; gap: 1px; overflow-wrap: anywhere; }

  @media (min-width: 900px) {
    .cards:not(.one) { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    /* on the left, with the numbers and the games one under the other on the right */
    .cards:not(.one) .versus { grid-row: 1 / span 2; }
  }
</style>
