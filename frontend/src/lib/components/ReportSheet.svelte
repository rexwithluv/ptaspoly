<script lang="ts">
  /*
   * Report a chat message or a person (#130). A closed list of reasons, a few optional words for
   * the administration and, where blocking makes sense, «block them too». The reported person is
   * never told; the administration reviews it in its panel.
   */
  import { api, ApiError } from '$lib/api';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import { toast } from '$lib/toast.svelte';
  import Icon from './Icon.svelte';
  import Sheet from './Sheet.svelte';

  const REPORT_REASONS = ['spam', 'insultos', 'acoso', 'contenido_sexual', 'otro'] as const;
  /** the same limit as the backend (services/reports.py MAX_DETAILS) */
  const MAX_DETAILS = 300;

  type Target = {
    kind: 'wall_message' | 'user';
    /** the message id or the person's account id */
    id: number;
    /** whose message, or who */
    name: string;
    /** the message text, to show what is being reported */
    excerpt?: string | null;
    /** how to block them too: by account id (Friends) or by @nick (the chat, where there is no id) */
    block?: { userId: number } | { nick: string } | null;
  };
  let { target, onclose, ondone }: { target: Target; onclose: () => void; ondone?: (r: { blocked: boolean }) => void } = $props();

  let reason = $state<(typeof REPORT_REASONS)[number] | null>(null);
  let details = $state('');
  let alsoBlock = $state(false);
  let busy = $state(false);
  let error = $state<string | null>(null);
  const title = $derived(t(target.kind === 'wall_message' ? 'report.title_message' : 'report.title_user', { name: target.name }));

  async function send(e: SubmitEvent) {
    e.preventDefault();
    if (!reason || busy) return;
    busy = true;
    error = null;
    try {
      await api('/reports', { method: 'POST', body: { kind: target.kind, id: target.id, reason, details: details.trim() || undefined } });
    } catch (err) {
      const code = err instanceof ApiError ? err.code : undefined;
      error = code === 'rate_limited' ? t('report.rate_limited') : errorMessage(code);
      busy = false;
      return;
    }
    // the report goes first: blocking ends a friendship, and the report needs to know they met
    let blocked = false;
    if (alsoBlock && target.block) {
      const by = target.block;
      try {
        if ('userId' in by) await api(`/friends/blocks?user_id=${by.userId}`, { method: 'POST' });
        else await api('/friends/blocks', { method: 'POST', body: { nick: by.nick } });
        blocked = true;
      } catch (err) {
        toast(t('report.block_failed', { why: errorMessage(err instanceof ApiError ? err.code : undefined) }), 'error', 6000);
      }
    }
    busy = false;
    toast(t(blocked ? 'report.sent_blocked' : 'report.sent', { name: target.name }), 'good');
    ondone?.({ blocked });
    onclose();
  }
</script>

<Sheet label={title} {onclose}>
  <h2 class="title"><Icon name="flag" /> {title}</h2>
  {#if target.excerpt}
    <blockquote class="quote">{target.excerpt}</blockquote>
  {/if}
  <form class="form" onsubmit={send}>
    <fieldset class="reasons" role="radiogroup" aria-labelledby="report-reason-legend" aria-required="true">
      <legend id="report-reason-legend">{t('report.reason')}</legend>
      {#each REPORT_REASONS as r, i (r)}
        <label class="opt" class:on={reason === r}>
          <!-- svelte-ignore a11y_autofocus -->
          <input type="radio" name="report-reason" value={r} bind:group={reason} required autofocus={i === 0} />
          <span><strong>{t(`report.reason.${r}`)}</strong><span class="small muted block">{t(`report.reason_help.${r}`)}</span></span>
        </label>
      {/each}
    </fieldset>
    <label class="details">{t('report.details')}
      <textarea rows="3" maxlength={MAX_DETAILS} bind:value={details} aria-describedby="report-details-help"></textarea>
    </label>
    <span id="report-details-help" class="small muted help">{t('report.details_help', { n: MAX_DETAILS - details.length })}</span>
    {#if target.block}
      <label class="check">
        <input type="checkbox" bind:checked={alsoBlock} aria-describedby="report-block-help" />
        <span>{t('report.also_block', { name: target.name })}<span class="small muted block" id="report-block-help">{t('report.also_block_help')}</span></span>
      </label>
    {/if}
    <p class="note small"><Icon name="shield" /> <span>{t('report.note')}</span></p>
    {#if error}<p class="error" role="alert">{error}</p>{/if}
    <div class="buttons">
      <button type="button" class="secondary" onclick={onclose}>{t('common.cancel')}</button>
      <button type="submit" disabled={!reason || busy}>{t('report.send')}</button>
    </div>
  </form>
</Sheet>

<style>
  .title { margin: 0; font-size: 1.2rem; display: flex; align-items: center; gap: 8px; overflow-wrap: anywhere; }
  .quote {
    margin: 0; padding: 8px 12px; border-left: 4px solid var(--line); background: var(--surface); border-radius: var(--radius-sm);
    white-space: pre-wrap; overflow-wrap: anywhere; max-height: 9em; overflow: auto;
  }
  .form { display: grid; gap: 12px; }
  .reasons { border: none; padding: 0; margin: 0; display: grid; gap: 6px; }
  .reasons legend { font-weight: 700; margin-bottom: 6px; padding: 0; }
  /* a choice: the radio says which one is chosen, the frame only helps */
  .opt {
    display: flex; gap: 10px; align-items: flex-start; padding: 8px 10px; border: 1.5px solid var(--control, var(--line));
    border-radius: var(--radius-choice, 12px); font-weight: 400; cursor: pointer; background: var(--surface);
  }
  .opt.on { border-color: var(--focus); box-shadow: 0 0 0 2px var(--focus); }
  .opt input { margin-top: 3px; flex: none; }
  .block { display: block; font-weight: 400; margin-top: 1px; }
  .details { display: grid; gap: 4px; }
  textarea { resize: vertical; }
  .help { margin-top: -8px; }
  .check { display: flex; gap: 10px; align-items: flex-start; font-weight: 400; }
  .check input { margin-top: 3px; flex: none; }
  .note { margin: 0; display: flex; gap: 8px; align-items: flex-start; }
  .error { margin: 0; }
  .buttons { display: flex; gap: 8px; justify-content: flex-end; flex-wrap: wrap; }
</style>
