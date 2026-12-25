<script lang="ts">
  import { api, ApiError } from '$lib/api';
  import { dayOf, errorMessage, t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { session } from '$lib/session.svelte';

  /** On Home while the address is not confirmed: until when, and the e-mail again. */
  const me = $derived(session.me);
  let said = $state<string | null>(null);
  async function resend() {
    try {
      await api('/me/resend-verification', { method: 'POST' });
      said = t('confirm_mail.sent', { email: me?.email });
    } catch (e) {
      said = errorMessage(e instanceof ApiError ? e.code : undefined);
    }
  }
</script>

{#if me?.verify_by && me.email_available && !me.must_verify}
  <section class="card verify" aria-labelledby="verify-title">
    <Icon name="mail" size="28px" />
    <div class="say">
      <h2 id="verify-title">{t('confirm_mail.title')}</h2>
      <p class="small" role="status">{said ?? t('confirm_mail.until', { email: me.email, day: dayOf(me.verify_by) })}</p>
    </div>
    <button class="secondary small" onclick={resend}>{t('confirm_mail.again')}</button>
  </section>
{/if}

<style>
  .verify { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; padding: 12px 14px; }
  .say { flex: 1; min-width: 12em; display: grid; gap: 2px; }
  h2, p { margin: 0; }
  h2 { font-size: 1.05rem; }
  p { overflow-wrap: anywhere; }
</style>
