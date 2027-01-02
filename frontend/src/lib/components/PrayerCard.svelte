<script lang="ts">
  /*
   * «Perdón divino» (optional rule): a debt you cannot cover even selling everything, once per
   * game. Three situations, one at a time: what would you do? Then you pray, or not. What you
   * answer changes the odds, which are never shown. At the BoyBerry, first of all, who you pray to.
   */
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { deeds, idolName, idolsHere, optionOrder, prayerIcon, type Answer, type Idol } from '$lib/prayer';
  import { setUi, ui } from '$lib/theme.svelte';

  let { questions, amount, to, busy, onpray, ondecline }: {
    questions: string[]; amount: number; to: string | null; busy: boolean;
    onpray: (answers: Answer[], idol: Idol | null) => void; ondecline: () => void;
  } = $props();
  let answers = $state<Answer[]>([]);
  // derived: opening the game straight here, this card is there before the page knows the board's voice
  const idols = $derived(idolsHere());
  let picked = $state<Idol | null>(null);
  const idol = $derived(idols.length ? (picked ?? ui.idol) : null);
  let confessing = $state(false);
  const choosing = $derived(idols.length > 0 && !confessing);
  const step = $derived(Math.min(answers.length, questions.length));
  const done = $derived(answers.length >= questions.length);
  let heading: HTMLElement | undefined = $state();

  function choose(a: Answer) {
    answers = [...answers, a];
    // the next situation (or the summary) is announced: the focus goes to its heading
    queueMicrotask(() => heading?.focus());
  }
  function confess() {
    confessing = true;
    if (idol && idol !== ui.idol) setUi({ idol }); // already chosen the next time
    queueMicrotask(() => heading?.focus());
  }
  function back() {
    if (!answers.length) confessing = false;
    answers = answers.slice(0, -1);
    queueMicrotask(() => heading?.focus());
  }
</script>

<div class="card stack pray" role="region" aria-labelledby="pray-title">
  <div class="top">
    <Icon name={prayerIcon(idol)} size="3.2em" />
    <h2 id="pray-title">{t('pray.title')}</h2>
    <p class="small muted">{t('pray.owe', { amount, to })}</p>
  </div>
  {#if choosing}
    <fieldset class="who">
      <legend tabindex="-1" bind:this={heading}>{t('pray.idol.who')}</legend>
      <div class="idols">
        {#each idols as one (one)}
          <label class="choice" class:on={idol === one}><input type="radio" name="idol" value={one} checked={idol === one} onchange={() => (picked = one)} /><Icon name={prayerIcon(one)} size="3.2em" /><span>{idolName(one)}</span></label>
        {/each}
      </div>
    </fieldset>
    <p class="small muted">{t('pray.intro')} {t('pray.idol.help')}</p>
  {:else if !done}
    {@const q = questions[step]}
    <p class="small step">{t('pray.step', { n: step + 1, of: questions.length })}</p>
    <div class="dots" aria-hidden="true">{#each questions as _, i (i)}<span class:on={i <= step}></span>{/each}</div>
    <h3 tabindex="-1" bind:this={heading} class="situation">{t(`pray.q.${q}`)} <span class="what">{t('pray.what')}</span></h3>
    <div class="options">
      {#each optionOrder(q) as a (a)}
        <button class="plain option" disabled={busy} onclick={() => choose(a)}>{t(`pray.q.${q}.${a}`)}</button>
      {/each}
    </div>
    {#if step === 0 && !idols.length}<p class="small muted">{t('pray.intro')}</p>{/if}
  {:else}
    <h3 tabindex="-1" bind:this={heading}>{t('pray.deeds')}</h3>
    <p class="confessed">{deeds(questions, answers, true)}.</p>
    <button class="send" disabled={busy} onclick={() => onpray(answers, idol)}><Icon name={prayerIcon(idol)} /> {t('pray.send', { idol: idolName(idol) })}</button>
  {/if}
  <div class="foot">
    {#if choosing}<button disabled={busy} onclick={confess}>{t('pray.idol.go')}</button>
    {:else if answers.length || idols.length}<button class="secondary" disabled={busy} onclick={back}><Icon name="back" />{t(answers.length ? 'pray.back' : 'pray.idol.back')}</button>{/if}
    <button class="quiet" disabled={busy} onclick={ondecline} aria-describedby="pray-decline-help">{t('pray.decline')}</button>
  </div>
  <p class="small muted" id="pray-decline-help">{t('pray.decline_help')} {t('pray.auto')}</p>
</div>

<style>
  .pray { border-left: 6px solid var(--icon-2); display: grid; grid-template-columns: minmax(0, 1fr); gap: 14px; }
  .pray > :global(*) { margin-block: 0; }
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
  .who { border: 0; margin: 0; padding: 0; min-width: 0; }
  .who legend { padding: 0; margin-bottom: 14px; font-weight: 800; font-size: 1.15rem; }
  .idols { display: grid; grid-template-columns: repeat(auto-fit, minmax(88px, 1fr)); gap: 10px; }
  .idols .choice { display: grid; justify-items: center; align-content: start; gap: 6px; padding: 12px 6px 10px; text-align: center; line-height: 1.25; cursor: pointer; }
  h3:focus, legend:focus { outline: none; }
</style>
