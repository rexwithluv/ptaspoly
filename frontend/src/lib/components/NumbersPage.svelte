<script lang="ts">
  /* All the numbers of somebody (v3), by subject: yours from your profile, or a friend's from theirs. */
  import { onMount } from 'svelte';
  import { api, ApiError } from '$lib/api';
  import { APP_NAME } from '$lib/brand';
  import { errorMessage, loc, t } from '$lib/i18n/index.svelte';
  import { groupThousands, ptas } from '$lib/money';
  import type { Numbers } from '$lib/profile';
  import BackLink from './BackLink.svelte';
  import DiceSums from './DiceSums.svelte';
  import ErrorBox from './ErrorBox.svelte';
  import Icon from './Icon.svelte';

  let { path }: { path: string } = $props();
  let data = $state<{ name: string; mine: boolean; numbers: Numbers } | null>(null);
  let error = $state<string | null>(null);
  onMount(() => {
    api(path).then((d) => (data = d)).catch((err) => {
      const code = err instanceof ApiError ? err.code : undefined;
      error = code === 'person_not_found' ? t('profile.not_friends') : errorMessage(code);
    });
  });
  const title = $derived(!data || data.mine ? t('num.title') : t('num.of', { name: data.name }));

  type Row = [label: string, value: string, help?: string];
  type Part = { key: string; icon: string; big: Row[]; rows: Row[] };
  const parts = $derived.by((): Part[] => {
    if (!data) return [];
    const { games: g, money: m, properties: p, deals: d, luck: l } = data.numbers;
    const n = groupThousands;
    const won = g.finished ? t('num.won_rate', { pct: Math.round((100 * g.won) / g.finished) }) : t('num.won');
    return [
      { key: 'games', icon: 'trophy', big: [[won, n(g.won)], [t('num.played'), n(g.played)]],
        rows: [[t('num.active'), n(g.active)], [t('num.second'), n(g.second)], [t('num.turns'), n(g.turns)], [t('num.streak'), n(g.on_time_streak)],
          [t('num.ruined'), n(g.ruined)], [t('num.bankruptcies'), n(g.bankruptcies)]] },
      { key: 'money', icon: 'coins', big: [[t('num.rent'), ptas(m.rent)], [t('num.rent_paid'), ptas(m.rent_paid)]],
        rows: [[t('num.top_rent'), ptas(m.top_rent)], [t('num.top_cash'), ptas(m.top_cash)], [t('num.salary'), ptas(m.salary)], [t('num.taxes'), ptas(m.taxes)]] },
      { key: 'properties', icon: 'house', big: [[t('num.bought'), n(p.bought)], [t('num.houses'), n(p.houses)]],
        rows: [[t('num.at_once'), n(p.at_once)], [t('num.finished'), n(p.finished), t('num.finished_help')], [t('num.mortgages'), n(p.mortgages)],
          ...(p.best_square ? [[t('num.best'), loc(p.best_square.name), t('num.best_gave', { amount: p.best_square.amount })] as Row] : [])] },
      { key: 'deals', icon: 'gavel', big: [[t('num.auctions'), n(d.auctions)], [t('num.trades'), n(d.trades)]],
        rows: [[t('num.bargains'), n(d.bargains)], [t('num.close_losses'), n(d.close_losses)]] },
      { key: 'luck', icon: 'dice', big: [[t('num.rolls'), n(l.rolls)], [t('num.doubles'), n(l.doubles)]],
        rows: [[t('num.jailed'), n(l.jailed)], [t('num.jail_doubles'), n(l.jail_doubles)], [t('num.cards'), n(l.cards)]] }
    ];
  });
</script>

<svelte:head><title>{title} · {APP_NAME}</title></svelte:head>

<div class="container stack numbers">
  <BackLink />
  <h1>{title}</h1>
  <ErrorBox message={error} />
  {#if data && !data.numbers.games.played}
    <div class="card"><p>{t(data.mine ? 'stats.none' : 'profile.none_yet')}</p></div>
  {:else if data}
    <div class="parts">
      {#each parts as part (part.key)}
        <section class="card" aria-labelledby="h-{part.key}">
          <h2 id="h-{part.key}"><Icon name={part.icon} size="1.3em" /> {t(`num.${part.key}`)}</h2>
          <dl class="big">{#each part.big as [label, value] (label)}<div><dt>{label}</dt><dd>{value}</dd></div>{/each}</dl>
          <dl class="rows">
            {#each part.rows as [label, value, help] (label)}
              <div><dt>{label}{#if help}<span class="muted small">{help}</span>{/if}</dt><dd>{value}</dd></div>
            {/each}
          </dl>
          {#if part.key === 'luck' && data.numbers.luck.rolls}<DiceSums sums={data.numbers.luck.sums} />{/if}
        </section>
      {/each}
    </div>
    <p class="muted small">{t('num.note')}</p>
  {/if}
</div>

<style>
  .numbers { max-width: 720px; }
  .parts { display: grid; gap: 16px; }
  .card > p { margin: 0; }
  h2 { display: flex; align-items: center; gap: 10px; margin: 0 0 12px; }
  dl { margin: 0; }
  dd { margin: 0; font-variant-numeric: tabular-nums; }
  .big { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .big div { display: flex; flex-direction: column-reverse; justify-content: flex-end; padding: 8px 10px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-2); }
  .big dt { font-size: 0.9rem; line-height: 1.3; overflow-wrap: anywhere; }
  .big dd { font-family: var(--f-display); font-size: 1.5rem; line-height: 1.2; }
  .rows { margin-top: 8px; }
  .rows div { display: flex; align-items: baseline; justify-content: space-between; gap: 16px; padding: 9px 0; border-top: 1px solid var(--line); }
  .rows div:first-child { border-top: 0; }
  .rows dt span { display: block; }
  .rows dd { font-weight: 700; text-align: right; overflow-wrap: anywhere; }
  @media (min-width: 900px) {
    .numbers { max-width: 1000px; }
    .parts { display: block; columns: 2; column-gap: 16px; }
    .parts .card { break-inside: avoid; margin-bottom: 16px; }
  }
</style>
