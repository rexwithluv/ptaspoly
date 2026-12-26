<script lang="ts">
  import { tick } from 'svelte';
  /* The mailbox: say what you want about the game. Only the administration reads it, and it can answer here. */
  import BackLink from '$lib/components/BackLink.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Field from '$lib/components/Field.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import { APP_NAME } from '$lib/brand';
  import { api, ApiError } from '$lib/api';
  import { askConfirm } from '$lib/confirm.svelte';
  import { FEEDBACK_KINDS, MAX_TEXT, type FeedbackKind, type MyFeedback } from '$lib/feedback';
  import { errorMessage, formatDateTime, t } from '$lib/i18n/index.svelte';
  import { session } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';
  import { keepUnsent, unsent } from '$lib/unsent';

  const draft = unsent('feedback', 'me');
  let kind = $state<FeedbackKind>(draft?.kind ?? 'idea');
  let text = $state(draft?.text ?? '');
  let busy = $state(false);
  let deleting = $state<number | null>(null);
  let problem = $state<string | null>(null);
  let failed = $state<string | null>(null);
  let sent = $state<MyFeedback[] | null>(null);
  let sentTitle = $state<HTMLElement>();
  $effect(() => keepUnsent('feedback', 'me', text.trim() ? { kind, text } : null));

  const why = (err: unknown) => errorMessage(err instanceof ApiError ? err.code : undefined);
  async function load() {
    failed = null;
    try {
      sent = (await api<{ messages: MyFeedback[] }>('/feedback')).messages;
      // the answers are on the screen now: the notice in the menu goes, the mark here stays until you leave
      if (sent.some((m) => m.unread)) {
        await api('/feedback/read', { method: 'POST' });
        if (session.me) session.me.feedback_replies = 0;
      }
    } catch (err) {
      if (!sent) failed = why(err);
    }
  }
  $effect(() => { load(); });

  async function send(e: SubmitEvent) {
    e.preventDefault();
    if (busy) return;
    const form = e.currentTarget as HTMLFormElement;
    problem = text.trim() ? null : t('feedback.empty');
    if (problem) return fix(form);
    busy = true;
    try {
      const mine = await api<MyFeedback>('/feedback', { method: 'POST', body: { kind, text: text.trim() } });
      sent = [mine, ...(sent ?? [])];
      text = '';
      toast(t('feedback.sent_toast'), 'good');
      sentTitle?.focus();
    } catch (err) {
      problem = err instanceof ApiError && err.code === 'rate_limited' ? t('feedback.rate_limited') : why(err);
      fix(form);
    } finally {
      busy = false;
    }
  }
  /** to the box with the problem written under it, which is then read out */
  async function fix(form: HTMLFormElement) {
    await tick();
    form.querySelector('textarea')?.focus();
  }
  async function remove(m: MyFeedback) {
    if (!(await askConfirm({ title: t('feedback.delete_title'), body: t(m.reply ? 'feedback.delete_body_reply' : 'feedback.delete_body'), confirm: t('feedback.delete'), danger: true }))) return;
    deleting = m.id;
    try {
      await api(`/feedback/${m.id}`, { method: 'DELETE' });
      sent = (sent ?? []).filter((x) => x.id !== m.id);
      toast(t('feedback.deleted_toast'), 'good');
      sentTitle?.focus();
    } catch (err) {
      toast(why(err), 'error');
    } finally {
      deleting = null;
    }
  }
</script>

<svelte:head><title>{t('feedback.title')} · {APP_NAME}</title></svelte:head>

<div class="container stack page">
  <BackLink />
  <header>
    <h1>{t('feedback.title')}</h1>
    <p>{t('feedback.intro')}</p>
  </header>
  <div class="cols">
    <form class="card" onsubmit={send} novalidate>
      <fieldset role="radiogroup" aria-labelledby="feedback-kind">
        <legend id="feedback-kind">{t('feedback.kind')}</legend>
        {#each FEEDBACK_KINDS as k (k)}
          <label class="choice" class:on={kind === k}><input type="radio" name="feedback-kind" value={k} bind:group={kind} />{t(`feedback.kind.${k}`)}</label>
        {/each}
      </fieldset>
      <Field label={t(`feedback.text.${kind}`)} error={problem} help={t('feedback.left', { n: MAX_TEXT - text.length })}>
        {#snippet children(attrs)}
          <textarea {...attrs} rows="6" maxlength={MAX_TEXT} bind:value={text} oninput={() => (problem = null)}></textarea>
        {/snippet}
      </Field>
      <p class="note small"><Icon name="shield" /><span>{t('feedback.private')} {t('feedback.report_hint')}</span></p>
      <button type="submit" disabled={busy}><Icon name="send" />{t('feedback.send')}</button>
    </form>

    <section aria-labelledby="feedback-sent">
      <h2 id="feedback-sent" tabindex="-1" bind:this={sentTitle}>{t('feedback.sent')}</h2>
      {#if failed}
        <ErrorBox message={failed} />
        <button class="secondary" onclick={load}>{t('common.retry')}</button>
      {:else if !sent}
        <p class="muted loading">{t('common.loading')}</p>
      {:else if !sent.length}
        <p class="muted">{t('feedback.none')}</p>
      {:else}
        <ul>
          {#each sent as m (m.id)}
            <li class="card" class:unread={m.unread}>
              <div class="head">
                <h3>{t(`feedback.kind.${m.kind}`)}</h3>
                {#if m.unread}<span class="badge new">{t('feedback.answered')}</span>{/if}
                <time class="muted small" datetime={m.at}>{formatDateTime(m.at)}</time>
              </div>
              <p class="words">{m.text}</p>
              {#if m.reply}
                <div class="reply">
                  <p class="from"><Icon name="mail" /><strong>{t('feedback.reply_from', { app: APP_NAME })}</strong> <time class="muted small" datetime={m.replied_at}>{formatDateTime(m.replied_at)}</time></p>
                  <p class="words">{m.reply}</p>
                </div>
              {/if}
              <div class="foot">
                {#if !m.reply}<span class="ok small"><Icon name="check" />{t('feedback.received')}</span>{/if}
                <button class="small quiet danger" disabled={deleting === m.id} onclick={() => remove(m)}><Icon name="alert" />{t('feedback.delete')}</button>
              </div>
            </li>
          {/each}
        </ul>
      {/if}
    </section>
  </div>
</div>

<style>
  .page { max-width: 1040px; }
  header p, header h1 { margin: 0; }
  header p { margin-top: 4px; max-width: 70ch; }
  .cols { display: grid; gap: 24px; align-items: start; }
  fieldset { border: 0; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
  legend { font-weight: 700; padding: 0; margin-bottom: 8px; }
  .choice { display: flex; align-items: center; min-height: 48px; padding: 8px 12px; cursor: pointer; }
  form, section { display: grid; gap: 14px; align-content: start; }
  form > button { justify-self: start; }
  textarea { resize: vertical; }
  .note, .from, .ok { display: flex; gap: 8px; align-items: flex-start; margin: 0; }
  h2, h3 { margin: 0; }
  h2 { font-size: 1.3rem; }
  h3 { font-size: 1rem; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 14px; }
  li { display: grid; gap: 10px; }
  .unread { box-shadow: 0 0 0 2px var(--accent); }
  .head { display: flex; flex-wrap: wrap; gap: 4px 8px; align-items: center; }
  .head time { margin-left: auto; }
  .new { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }
  .words { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; }
  .reply { display: grid; gap: 6px; padding: 10px 12px; background: var(--surface-2); border-left: 4px solid var(--primary); border-radius: var(--radius-sm); }
  .from { flex-wrap: wrap; align-items: center; }
  .foot { display: flex; align-items: center; justify-content: flex-end; gap: 8px; }
  .ok { align-items: center; margin-right: auto; }
  .ok :global(svg) { color: var(--good); }
  @media (min-width: 900px) { .cols { grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); } }
</style>
