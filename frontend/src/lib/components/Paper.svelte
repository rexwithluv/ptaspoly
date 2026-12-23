<script lang="ts">
  import { base } from '$app/paths';
  import { APP_NAME } from '$lib/brand';
  import { i18n, t } from '$lib/i18n/index.svelte';
  import type { GameRow } from '$lib/turns.svelte';

  /*
   * "O Xornal de PtasPoly" (#78): the home screen the first time you come in each day, told like
   * a newspaper. The lead story is your most urgent game; the briefs are the last day's news.
   */
  type Brief = { game: string; text: string };
  let {
    name, urgent, more, timeLeft, briefs, figures, onclose
  }: {
    name: string;
    urgent: GameRow | null;
    /** other games where it is your turn */
    more: number;
    /** the time alone («5 h 3 min»): the headline puts it in a sentence */
    timeLeft: (g: GameRow) => string;
    briefs: Brief[];
    figures: string[];
    onclose: () => void;
  } = $props();

  const date = $derived(new Intl.DateTimeFormat(i18n.locale === 'gl' ? 'gl-ES' : 'es-ES', { weekday: 'long', day: 'numeric', month: 'long' }).format(new Date()));
  const headline = $derived.by(() => {
    if (!urgent) return t('paper.head_quiet', { app: APP_NAME });
    const p = { name, game: urgent.name, time: timeLeft(urgent) };
    if (urgent.my_rank === 1 && (urgent.players_in ?? 0) > 1) return t('paper.head_lead', p);
    if (urgent.my_cash != null && urgent.my_cash < 200) return t('paper.head_ruin', p);
    return t('paper.head_turn', p);
  });
  const lead = $derived(briefs[0] && !urgent ? briefs[0] : null);
  const rest = $derived(briefs.slice(lead ? 1 : 0, (lead ? 1 : 0) + 3));
</script>

<article class="xornal" aria-labelledby="paper-title">
  <header class="mast">
    <svg class="seal" aria-hidden="true"><use href="#i-seal" /></svg>
    <h1 id="paper-title">{t('paper.masthead', { app: APP_NAME })}</h1>
    <p class="edition">{t('paper.edition', { date, name })}</p>
  </header>

  <section class="lead">
    <h2>{headline}</h2>
    {#if urgent}
      {#if more}<p class="dek">{t('paper.more', { n: more })}</p>{/if}
      <a class="btn play" href="{base}/games/{urgent.id}">{t('paper.play')}</a>
    {:else if lead}
      <p class="dek"><span class="tag">{lead.game}</span> {lead.text}</p>
    {/if}
  </section>

  {#if rest.length}
    <section class="briefs" aria-label={t('paper.briefs')}>
      {#each rest as b, i (i)}
        <div class="brief"><h3>{b.game}</h3><p>{b.text}</p></div>
      {/each}
    </section>
  {/if}

  {#if figures.length}
    <aside class="figures" aria-labelledby="paper-figures">
      <h3 id="paper-figures">{t('paper.figures')}</h3>
      {#each figures as f, i (i)}<p>{f}</p>{/each}
    </aside>
  {/if}

  <button class="secondary to-summary" onclick={onclose}>{t('paper.to_summary')}</button>
</article>

<style>
  .xornal { background: var(--surface); color: var(--text); border: 2px solid var(--text); border-radius: 6px; padding: 18px 18px 22px; display: grid; gap: 14px; }
  .xornal { position: relative; }
  .seal { position: absolute; top: -14px; right: -10px; width: 56px; height: 56px; transform: rotate(6deg); filter: drop-shadow(0 2px 0 rgb(0 0 0 / 0.18)); }
  .mast { text-align: center; border-bottom: 3px double var(--text); padding-bottom: 8px; }
  .mast h1 { margin: 0; font-family: var(--f-display, var(--f-heading)); font-size: clamp(1.9rem, 7vw, 2.6rem); line-height: 1.05; }
  .edition { margin: 6px 0 0; font-family: var(--f-label, var(--f-heading)); font-size: 0.8rem; letter-spacing: 0.1em; text-transform: uppercase; color: var(--muted); }
  .lead { display: grid; gap: 8px; border-bottom: 1px solid var(--text); padding-bottom: 14px; }
  .lead h2 { margin: 0; font-family: var(--f-display, var(--f-heading)); font-size: clamp(1.45rem, 5.5vw, 2rem); line-height: 1.12; }
  .dek { margin: 0; font-style: italic; color: var(--muted); }
  .tag { font-style: normal; font-weight: 700; color: var(--text); }
  .play { justify-self: start; }
  .briefs { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); gap: 14px; border-bottom: 1px solid var(--text); padding-bottom: 14px; }
  .brief h3 { margin: 0 0 4px; font-family: var(--f-label, var(--f-heading)); font-size: 0.95rem; text-transform: uppercase; letter-spacing: 0.04em; }
  .brief p { margin: 0; line-height: 1.4; }
  .figures { border: 1px solid var(--text); background: var(--surface-2, var(--surface)); color: var(--text); padding: 10px 12px; display: grid; gap: 6px; }
  .figures h3 { margin: 0; font-family: var(--f-label, var(--f-heading)); font-size: 0.85rem; letter-spacing: 0.1em; text-transform: uppercase; }
  .figures p { margin: 0; }
  .to-summary { justify-self: center; }
  /* on a phone the title takes the whole width: the seal is smaller and the title starts below it */
  @media (max-width: 560px) { .seal { width: 40px; height: 40px; top: -14px; right: -6px; } .mast { padding-top: 16px; } }
</style>
