<script lang="ts">
  /* The mailbox, for the administration: read, answer (once) or put away. Who wrote it is told only of the answer. */
  import Icon from '$lib/components/Icon.svelte';
  import { api, ApiError } from '$lib/api';
  import { MAX_TEXT, PROGRESS_ICON, type FeedbackKind, type Progress } from '$lib/feedback';
  import { errorMessage, formatDateTime, t } from '$lib/i18n/index.svelte';
  import { toast } from '$lib/toast.svelte';
  import Filters from './Filters.svelte';
  import { FEEDBACK_FILTERS, type FeedbackFilter, type FeedbackStatus } from './types';

  type Person = { id: number; name: string; username: string | null };
  type Row = { id: number; kind: FeedbackKind; text: string; status: FeedbackStatus; at: string; app_version: string | null; from: Person;
    reply: string | null; replied_at: string | null; replied_by: string | null;
    progress?: Progress; done_in?: string | null; draft?: string | null; issue?: { number: number; url: string } | null };
  type Page = { counts: Record<FeedbackStatus, number>; messages: Row[]; more: boolean };
  let { filter, onfilter, onaccount, oncount }: {
    filter: FeedbackFilter; onfilter: (f: FeedbackFilter) => void; onaccount: (p: Person) => void; oncount: (open: number) => void;
  } = $props();

  let page = $state<Page | null>(null);
  let problem = $state<string | null>(null);
  let writing = $state<number | null>(null);
  let answers = $state<Record<number, string>>({});
  let working = $state<number | null>(null);
  const why = (err: unknown) => errorMessage(err instanceof ApiError ? err.code : undefined);

  async function load(which: FeedbackFilter, append = false) {
    try {
      const r = await api<Page>(`/admin/feedback?status=${which}&offset=${append ? page?.messages.length ?? 0 : 0}`);
      if (which !== filter) return; // another filter was chosen meanwhile
      page = append && page ? { ...r, messages: [...page.messages, ...r.messages] } : r;
      oncount(r.counts.open);
    } catch (err) {
      problem = why(err);
    }
  }
  $effect(() => { page = null; load(filter); });

  async function step(m: Row, path: string, body: unknown, done: string) {
    if (working) return;
    working = m.id;
    problem = null;
    try {
      await api(`/admin/feedback/${m.id}/${path}`, { method: 'POST', body });
      toast(done, 'good');
      writing = null;
      delete answers[m.id];
    } catch (err) {
      problem = why(err);
    } finally {
      working = null;
    }
    await load(filter);
  }
  /** the draft, if there is one, is already in the box: it is only sent when you say so */
  function write(m: Row) {
    answers[m.id] ??= m.draft ?? '';
    writing = m.id;
  }
  const count = (f: FeedbackFilter) => page ? (f === 'all' ? page.counts.open + page.counts.answered + page.counts.archived : page.counts[f]) : undefined;
  const who = (p: Person) => `${p.name}${p.username ? ` (@${p.username})` : ''}`;
</script>

<section class="card" aria-labelledby="fb-title">
  <h2 id="fb-title">{t('admin.tab.feedback')}</h2>
  <p class="muted small">{t('admin.fb.help')}</p>
  <Filters label={t('admin.fb.filters')} value={filter} onpick={onfilter}
    items={FEEDBACK_FILTERS.map((f) => ({ key: f, text: t(`admin.fb.filter.${f}`), count: count(f), alert: f === 'open' && !!page?.counts.open }))} />
  {#if problem}<p class="error" role="alert">{problem}</p>{/if}
  {#if !page}
    {#if !problem}<p class="muted">{t('common.loading')}</p>{/if}
  {:else if !page.messages.length}
    <p class="muted">{t(filter === 'open' ? 'admin.fb.empty_open' : 'admin.fb.empty')}</p>
  {:else}
    <ul>
      {#each page.messages as m (m.id)}
        <li>
          <div class="head">
            <h3>{t(`feedback.kind.${m.kind}`)}</h3>
            {#if filter === 'all'}<span class="badge">{t(`admin.fb.status.${m.status}`)}</span>{/if}
            {#if m.progress === 'doing' || m.progress === 'done'}<span class="badge"><Icon name={PROGRESS_ICON[m.progress]} />{t(`feedback.progress.${m.progress}`)}{m.done_in ? ` · ${m.done_in}` : ''}</span>{/if}
            <time class="muted small" datetime={m.at}>{formatDateTime(m.at)}</time>
          </div>
          <blockquote>{m.text}</blockquote>
          <p class="small muted">{who(m.from)}{m.app_version ? ` · ${t('admin.fb.version', { v: m.app_version })}` : ''}</p>
          {#if m.reply}
            <div class="reply">
              <p class="small"><strong>{t('admin.fb.replied')}</strong> <span class="muted">{m.replied_by ? `${m.replied_by} · ` : ''}{formatDateTime(m.replied_at)}</span></p>
              <p class="words">{m.reply}</p>
            </div>
          {/if}
          {#if m.draft && !m.reply && writing !== m.id}
            <div class="draft">
              <p class="small"><strong>{t('admin.fb.draft')}</strong> <span class="muted">{t('admin.fb.draft_help')}</span></p>
              <p class="words">{m.draft}</p>
            </div>
          {/if}
          {#if writing === m.id}
            <form class="answer" onsubmit={(e) => { e.preventDefault(); if (answers[m.id]?.trim()) step(m, 'reply', { text: answers[m.id].trim() }, t('admin.fb.replied_toast', { name: m.from.name })); }}>
              <label for="fb-{m.id}">{t('admin.fb.answer_to', { name: m.from.name })}</label>
              <!-- svelte-ignore a11y_autofocus -->
              <textarea id="fb-{m.id}" rows="4" maxlength={MAX_TEXT} autofocus bind:value={answers[m.id]} aria-describedby="fb-help-{m.id}"></textarea>
              <p id="fb-help-{m.id}" class="muted small">{t('admin.fb.answer_help')}</p>
              <div class="actions">
                <button type="submit" class="small" disabled={working === m.id || !answers[m.id]?.trim()}><Icon name="send" />{t('admin.fb.send')}</button>
                <button type="button" class="small secondary" onclick={() => (writing = null)}>{t('common.cancel')}</button>
              </div>
            </form>
          {:else}
            <div class="actions">
              {#if !m.reply}<button class="small" onclick={() => write(m)}>{t(m.draft ? 'admin.fb.review' : 'admin.fb.answer')}</button>{/if}
              {#if m.status === 'open'}<button class="small secondary" disabled={working === m.id} onclick={() => step(m, 'archive', undefined, t('admin.fb.archived_toast'))}>{t('admin.fb.archive')}</button>{/if}
              <button class="small secondary" onclick={() => onaccount(m.from)}>{t('admin.rep.see_account')}</button>
              {#if m.issue}<a class="btn small secondary" href={m.issue.url} target="_blank" rel="noreferrer"><Icon name="list" />{t('admin.fb.issue', { n: m.issue.number })}</a>{/if}
            </div>
          {/if}
        </li>
      {/each}
    </ul>
    {#if page.more}<button class="secondary" onclick={() => load(filter, true)}>{t('admin.fb.more')}</button>{/if}
  {/if}
</section>

<style>
  h2, h3, p { margin: 0; }
  section { display: grid; gap: 12px; }
  h2 { font-size: 1.1rem; }
  h3 { font-size: 1rem; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 12px; }
  li { display: grid; gap: 8px; padding: 12px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-2); min-width: 0; }
  .head { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; }
  .head time { margin-left: auto; }
  blockquote, .reply { margin: 0; padding: 8px 12px; border-left: 4px solid var(--text); background: var(--surface); border-radius: var(--radius-sm); }
  blockquote, .words { white-space: pre-wrap; overflow-wrap: anywhere; }
  .reply { border-left-color: var(--primary); display: grid; gap: 4px; }
  .draft { display: grid; gap: 4px; padding: 8px 12px; border: 2px dashed var(--text); border-radius: var(--radius-sm); }
  .answer { display: grid; gap: 6px; }
  .answer label { font-weight: 700; }
  .actions { display: flex; flex-wrap: wrap; gap: 8px; }
</style>
