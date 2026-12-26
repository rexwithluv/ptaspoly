<script lang="ts">
  /* Somebody is praying (you or someone else): God answers at `until`; meanwhile their turns are skipped. */
  import { onMount } from 'svelte';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { deeds, prayerIcon, timeLeft, type Answer } from '$lib/prayer';

  let { mine, who, until, amount, to, questions, answers }: {
    mine: boolean; who: string; until: string | null; amount: number; to: string | null; questions: string[]; answers: Answer[];
  } = $props();
  let now = $state(Date.now());
  onMount(() => {
    const timer = setInterval(() => (now = Date.now()), 1000);
    return () => clearInterval(timer);
  });
  const left = $derived(timeLeft(until, now));
</script>

<div class="card praying" class:mine role="status">
  <Icon name={prayerIcon()} size={mine ? '3.2em' : '2.2em'} />
  <div class="stack text">
    <h2>{mine ? t('pray.praying.title') : t('pray.other.title', { who })}</h2>
    <p class="clock">
      <Icon name="clock" />
      {#if left}<span class="time" aria-hidden="true">{left}</span><span class="vh">{t('pray.left', { time: left })}</span>{:else}<span>{t('pray.soon')}</span>{/if}
    </p>
    <p class="small">{mine ? t('pray.praying.body', { amount, to }) : t('pray.other.body')}</p>
    {#if mine && questions.length}
      <p class="small"><strong>{t('pray.deeds')}:</strong> {deeds(questions, answers, true)}.</p>
    {/if}
  </div>
</div>

<style>
  .praying { display: flex; gap: 12px; align-items: flex-start; border-left: 6px solid var(--icon-2); }
  .praying.mine { flex-direction: column; align-items: center; text-align: center; }
  .text { gap: 6px; }
  .text h2, .text p { margin: 0; }
  .praying:not(.mine) h2 { font-size: 1.05rem; }
  .clock { display: inline-flex; align-items: center; gap: 6px; justify-content: inherit; font-weight: 700; }
  .mine .clock { justify-content: center; font-size: 1.6rem; }
  .time { font-variant-numeric: tabular-nums; }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
