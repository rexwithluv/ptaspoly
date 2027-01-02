<script lang="ts">
  /*
   * "O Xornal" (v3): the news of your games and of your friends, the biggest one on the front page.
   * Each one takes a reaction from each person: another one replaces it, the same one takes it off.
   */
  import { base } from '$app/paths';
  import { api, ApiError } from '$lib/api';
  import { agoText, headline, isBuilding, newsIcon, newsPath, newsPlace, REACTIONS, type NewsItem, type Reaction, type Reactions } from '$lib/home';
  import { errorMessage, i18n, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { topBuildingIcon } from '$lib/icons/square-icon';
  import { toast } from '$lib/toast.svelte';
  import Medal from './Medal.svelte';
  import Piece from './Piece.svelte';

  let { news = $bindable(), now, quiet }: { news: NewsItem[]; now: number; /** said when there is no news */ quiet: string } = $props();

  const date = $derived(new Intl.DateTimeFormat(i18n.locale === 'gl' ? 'gl-ES' : 'es-ES', { weekday: 'long', day: 'numeric', month: 'long' }).format(new Date(now)));
  let busy = $state<string | null>(null);

  async function react(n: NewsItem, kind: Reaction) {
    if (busy) return;
    busy = n.id;
    try {
      const reactions = await api<Reactions>(`/me/news/${n.id}/reaction`, { method: 'PUT', body: { kind: n.reactions.mine === kind ? null : kind } });
      news = news.map((x) => (x.id === n.id ? { ...x, reactions } : x));
    } catch (e) {
      toast(errorMessage(e instanceof ApiError ? e.code : undefined), 'error');
    } finally {
      busy = null;
    }
  }
</script>

{#snippet story(n: NewsItem)}
  {@const path = newsPath(n)}
  <h3>{#if path}<a href="{base}{path}">{headline(n)}</a>{:else}{headline(n)}{/if}</h3>
  <p class="where">{[newsPlace(n), agoText(n.at, now)].filter(Boolean).join(' · ')}</p>
  {#if n.who?.me}
    {#if REACTIONS.some((r) => n.reactions[r.kind])}
      <ul class="got" aria-label={t('home.react.got')}>
        {#each REACTIONS.filter((r) => n.reactions[r.kind]) as r (r.kind)}
          <li><Icon name={r.icon} />{n.reactions[r.kind]}<span class="for-reader">{t(`home.react.${r.kind}`)}</span></li>
        {/each}
      </ul>
    {/if}
  {:else}
    <div class="react" role="group" aria-label={t('home.react', { title: headline(n) })}>
      {#each REACTIONS as r (r.kind)}
        {@const on = n.reactions.mine === r.kind}
        {@const many = n.reactions[r.kind]}
        <button class="secondary small" class:mine={on} aria-pressed={on} aria-label={many ? `${t(`home.react.${r.kind}`)}: ${many}` : undefined} onclick={() => react(n, r.kind)}>
          <Icon name={r.icon} />{many || t(`home.react.${r.kind}`)}
        </button>
      {/each}
    </div>
  {/if}
{/snippet}

<section class="xornal" aria-labelledby="xornal">
  <header>
    <h2 id="xornal">O Xornal</h2>
    <p>{t('home.paper', { date })}</p>
  </header>
  {#if news.length}
    {@const [lead, ...rest] = news}
    {@const icon = newsIcon(lead)}
    <article class="lead">
      {#if isBuilding(lead) || icon || lead.achievement}
        <div class="picture" aria-hidden="true">
          {#if lead.achievement}<span class="medal-box"><Medal name={lead.achievement.key} level={lead.count} state="gold" size={86} /></span>
          {:else if icon}<Icon name={icon} size="84px" />{:else}<Icon name="house" size="34px" /><Icon name={topBuildingIcon(lead.voice)} size="78px" /><Icon name="house" size="34px" />{/if}
          {#if lead.who}<span class="by"><Piece piece={lead.who.piece} color={lead.who.color} size={40} ring /></span>{/if}
        </div>
      {/if}
      {@render story(lead)}
    </article>
    {#each rest as n (n.id)}
      <article class="brief">
        <span class="who" aria-hidden="true">{#if n.achievement}<Medal name={n.achievement.key} level={n.count} size={44} />{:else if n.who}<Piece piece={n.who.piece} color={n.who.color} size={44} ring />{/if}</span>
        <div>{@render story(n)}</div>
      </article>
    {/each}
  {:else}
    <p class="quiet">{quiet}</p>
  {/if}
</section>

<style>
  .xornal { background: var(--surface); color: var(--text); border: 2px solid var(--board-line); border-radius: var(--radius); box-shadow: var(--card-shadow, none); }
  header { text-align: center; margin: 0 14px; padding: 12px 0 8px; border-bottom: 4px double var(--text); }
  h2 { margin: 0; font-family: var(--f-display, var(--f-heading)); font-weight: 400; font-size: 2.1rem; line-height: 1.05; }
  header p { margin: 2px 0 0; font-size: 0.9rem; color: var(--muted); }
  header p::first-letter { text-transform: uppercase; }
  article { padding: 14px; }
  article + article { border-top: 1px solid var(--line); }
  h3 { margin: 0; overflow-wrap: anywhere; }
  h3 a { color: inherit; text-decoration: none; }
  h3 a:hover { text-decoration: underline; }
  .lead h3 { font-family: var(--f-display, var(--f-heading)); font-weight: 400; font-size: 1.5rem; line-height: 1.15; }
  .brief { display: grid; grid-template-columns: 44px minmax(0, 1fr); gap: 12px; }
  .brief h3 { font-family: inherit; font-weight: 700; font-size: 1.08rem; line-height: 1.25; }
  .who { line-height: 0; }
  .where { margin: 4px 0 0; font-size: 0.92rem; color: var(--muted); }
  .picture { position: relative; display: flex; align-items: flex-end; justify-content: center; gap: 28px; height: 112px; margin-bottom: 10px; line-height: 0; color: var(--text);
    --sq-bg: var(--surface-2); background: var(--surface-2); border: 1px solid var(--line); border-bottom: 9px solid var(--g4); border-radius: var(--radius-sm); }
  .picture > :global(svg) { margin-bottom: -2px; }
  .medal-box { align-self: center; }
  .by { position: absolute; right: 14px; top: 12px; }
  .react, .got { display: flex; flex-wrap: wrap; gap: 6px; margin: 10px 0 0; padding: 0; list-style: none; }
  :global(:root[data-skin]) .react button.small.small { gap: 6px; padding-inline: 10px; font-family: inherit; font-size: 0.92rem; font-weight: 600; text-transform: none; letter-spacing: 0; }
  :global(:root[data-skin]) .react button.small.small:not(.mine) { border: 1.5px solid var(--control, var(--btn-edge-2)); background: transparent; box-shadow: none; }
  :global(:root[data-skin]) .react button.small.small.mine { border: 2px solid var(--accent); background: var(--surface-2); box-shadow: 0 0 0 1px var(--accent); font-weight: 800; }
  .got { gap: 14px; color: var(--muted); font-weight: 700; }
  .got li { display: inline-flex; align-items: center; gap: 5px; }
  .quiet { margin: 0; padding: 18px 14px; text-align: center; font-style: italic; }
  .for-reader { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
