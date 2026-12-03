<script lang="ts">
  /*
   * The @nick field (#111): its form is checked as you type, and a moment after you stop the
   * server says whether it is free; if not, it offers free ones. Saving still checks it again.
   */
  import { api } from '$lib/api';
  import { t } from '$lib/i18n/index.svelte';
  import { nickFormatProblem, normalizeNick } from '$lib/nick';

  let {
    value = $bindable(''), current = null, help, placeholder = '', id = 'nick'
  }: { value?: string; current?: string | null; help: string; placeholder?: string; id?: string } = $props();

  type Answer = { nick: string; status: 'free' | 'taken' | 'yours' | 'bad_format' | 'reserved'; suggestions: string[] };
  let answer = $state<Answer | null>(null);
  let checking = $state(false);
  let asked = 0;

  const nick = $derived(normalizeNick(value));
  const problem = $derived(nick ? nickFormatProblem(nick) : null);

  $effect(() => {
    const n = nick;
    answer = null;
    if (!n || nickFormatProblem(n)) { checking = false; return; }
    if (current && n === current) { answer = { nick: n, status: 'yours', suggestions: [] }; checking = false; return; }
    checking = true;
    const mine = ++asked;
    const timer = setTimeout(async () => {
      try {
        const a = await api<Answer>(`/users/nick-available?nick=${encodeURIComponent(n)}`);
        if (mine === asked) answer = a;
      } catch {
        /* too many checks or offline: saving will say it */
      } finally {
        if (mine === asked) checking = false;
      }
    }, 400);
    return () => clearTimeout(timer);
  });

  const message = $derived.by(() => {
    if (problem) return { text: t(`nick.${problem}`), bad: true };
    if (checking) return { text: t('nick.checking'), bad: false };
    if (!answer) return null;
    if (answer.status === 'free') return { text: t('nick.free', { nick: answer.nick }), bad: false, good: true };
    if (answer.status === 'yours') return { text: t('nick.yours'), bad: false };
    if (answer.status === 'reserved') return { text: t('nick.reserved'), bad: true };
    if (answer.status === 'taken') return { text: t('nick.taken', { nick: answer.nick }), bad: true };
    return { text: t('nick.chars'), bad: true };
  });
</script>

<div class="nickfield">
  <label for="{id}-input">{t('profile.username')}</label>
  <span class="nick"><span aria-hidden="true">@</span><input id="{id}-input" maxlength="21" autocapitalize="none" autocomplete="username"
    spellcheck="false" {placeholder} aria-describedby="{id}-status {id}-help" aria-invalid={message?.bad ? 'true' : undefined}
    bind:value /></span>
  <p id="{id}-status" class="status small" class:bad={message?.bad} class:good={message?.good} aria-live="polite">{message?.text ?? ''}</p>
  {#if answer?.suggestions.length}
    <div class="tries">
      <span class="small">{t('nick.try')}</span>
      {#each answer.suggestions as s (s)}
        <button type="button" class="small secondary" aria-label={t('nick.use', { nick: s })} onclick={() => (value = s)}>@{s}</button>
      {/each}
    </div>
  {/if}
  <span class="small muted help" id="{id}-help">{help}</span>
</div>

<style>
  .nickfield { display: grid; gap: 4px; }
  .nickfield label { font-weight: 700; }
  .nick { display: flex; align-items: center; gap: 4px; font-weight: 700; }
  .nick input { flex: 1; }
  .status { margin: 0; min-height: 1.4em; font-weight: 700; }
  .status.bad { color: var(--bad); }
  .status.good { color: var(--text); }
  .tries { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .tries button { margin: 0; }
  .help { font-weight: 400; }
</style>
