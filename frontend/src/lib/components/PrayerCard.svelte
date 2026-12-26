<script lang="ts">
  /*
   * «Perdón divino» (optional rule): a debt you cannot cover even selling everything, once per
   * game. Three situations, one at a time: what would you do? Then you pray, or not. What you
   * answer changes the odds, which are never shown.
   */
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { deeds, optionOrder, prayerIcon, type Answer } from '$lib/prayer';

  let { questions, amount, to, busy, onpray, ondecline }: {
    questions: string[]; amount: number; to: string | null; busy: boolean;
    onpray: (answers: Answer[]) => void; ondecline: () => void;
  } = $props();
  let answers = $state<Answer[]>([]);
  const step = $derived(Math.min(answers.length, questions.length));
  const done = $derived(answers.length >= questions.length);
  let heading: HTMLHeadingElement | undefined = $state();

  function choose(a: Answer) {
    answers = [...answers, a];
    // the next situation (or the summary) is announced: the focus goes to its heading
    queueMicrotask(() => heading?.focus());
  }
  function back() {
    answers = answers.slice(0, -1);
    queueMicrotask(() => heading?.focus());
  }
</script>

<div class="card stack pray" role="region" aria-labelledby="pray-title">
  <div class="top">
    <Icon name={prayerIcon()} size="3.2em" />
    <h2 id="pray-title">{t('pray.title')}</h2>
    <p class="small muted">{t('pray.owe', { amount, to })}</p>
  </div>
  {#if !done}
    {@const q = questions[step]}
    <p class="small step">{t('pray.step', { n: step + 1, of: questions.length })}</p>
    <div class="dots" aria-hidden="true">{#each questions as _, i (i)}<span class:on={i <= step}></span>{/each}</div>
    <h3 tabindex="-1" bind:this={heading} class="situation">{t(`pray.q.${q}`)} <span class="what">{t('pray.what')}</span></h3>
    <div class="options">
      {#each optionOrder(q) as a (a)}
        <button class="plain option" disabled={busy} onclick={() => choose(a)}>{t(`pray.q.${q}.${a}`)}</button>
      {/each}
    </div>
    {#if step === 0}<p class="small muted">{t('pray.intro')}</p>{/if}
  {:else}
    <h3 tabindex="-1" bind:this={heading}>{t('pray.deeds')}</h3>
    <p class="confessed">{deeds(questions, answers, true)}.</p>
    <button class="send" disabled={busy} onclick={() => onpray(answers)}><Icon name={prayerIcon()} /> {t('pray.send')}</button>
  {/if}
  <div class="foot">
    {#if answers.length}<button class="secondary" disabled={busy} onclick={back}><Icon name="back" />{t('pray.back')}</button>{/if}
    <button class="quiet" disabled={busy} onclick={ondecline} aria-describedby="pray-decline-help">{t('pray.decline')}</button>
  </div>
  <p class="small muted" id="pray-decline-help">{t('pray.decline_help')} {t('pray.auto')}</p>
</div>

<style>
  .pray { border-left: 6px solid var(--icon-2); }
  .pray p, .pray h2, .pray h3 { margin: 0; }
  .top { display: grid; justify-items: center; text-align: center; gap: 4px; }
  .step { text-align: center; color: var(--muted); }
  .dots { display: flex; justify-content: center; gap: 6px; }
  .dots span { width: 26px; height: 5px; border-radius: 3px; background: var(--line); }
  .dots span.on { background: var(--accent); }
  .situation { font-size: 1.15rem; line-height: 1.35; }
  .what { display: block; font-weight: 400; font-size: 1rem; margin-top: 4px; }
  .options { display: grid; gap: 8px; }
  .option { text-align: left; padding: 12px 14px; min-height: 48px; border: 2px solid var(--line); border-radius: var(--radius-choice, 12px);
    background: var(--surface); color: var(--text); font: inherit; line-height: 1.35; cursor: pointer; }
  .option:hover:not(:disabled) { border-color: var(--accent); }
  .option:focus-visible { outline: 3px solid var(--focus, var(--accent)); outline-offset: 2px; }
  .confessed { line-height: 1.45; }
  .send { justify-self: start; display: inline-flex; align-items: center; gap: 8px; }
  .foot { display: flex; gap: 8px; flex-wrap: wrap; }
  h3:focus { outline: none; }
</style>
