<script lang="ts">
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import BackLink from '$lib/components/BackLink.svelte';
  import { api } from '$lib/api';
  import { APP_NAME } from '$lib/brand';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import { askDoor } from '$lib/door.svelte';
  import Field from '$lib/components/Field.svelte';
  import { FormErrors } from '$lib/form-errors.svelte';
  import { i18n, setLocale, t } from '$lib/i18n/index.svelte';
  import { nextOf, withNext } from '$lib/next';
  import { session } from '$lib/session.svelte';

  /* Waiting list (#27): leave your address, confirm it, and someone from the administration lets you in. */
  let form = $state({ email: '', display_name: '', adult: false, accept_privacy: false, website: '' });
  let sent = $state(false);
  let busy = $state(false);
  const errors = new FormErrors(['email', 'display_name']);
  let formEl = $state<HTMLFormElement | null>(null);
  let done: HTMLElement | undefined = $state();

  // with the registration open there is nothing to wait for (v3)
  const next = $derived(nextOf(page.url, base));
  let asked = false;
  $effect(() => {
    if (!session.loaded || asked) return;
    asked = true;
    if (session.me) goto(next ?? `${base}/`, { replaceState: true });
    else askDoor().then((open) => { if (open) goto(`${base}${withNext('/register', next)}`, { replaceState: true }); });
  });

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    busy = true;
    errors.clear();
    try {
      await api('/access-requests', { method: 'POST', body: { ...form, locale: i18n.locale } });
      sent = true;
      queueMicrotask(() => done?.focus());
    } catch (err) {
      await errors.show(err, formEl);
    } finally {
      busy = false;
    }
  }
</script>

<svelte:head><title>{t('join.title')} · {APP_NAME}</title></svelte:head>

<div class="narrow stack">
  <BackLink />
  <h1>{t('join.title')}</h1>
  {#if sent}
    <div class="card stack sent" tabindex="-1" bind:this={done} role="status">
      <h2>{t('join.sent_title')}</h2>
      <p>{t('join.sent', { email: form.email })}</p>
      <p class="muted small">{t('join.sent_later')}</p>
    </div>
  {:else}
    <p class="muted">{t('join.intro', { app: APP_NAME })}</p>
    <form class="card stack" onsubmit={submit} bind:this={formEl}>
      <ErrorBox message={errors.top} />
      <Field label={t('auth.email')} error={errors.of('email')}>
        {#snippet children(a)}<input {...a} type="email" required maxlength="254" autocomplete="email" bind:value={form.email} />{/snippet}
      </Field>
      <Field label={t('join.name')} error={errors.of('display_name')}>
        {#snippet children(a)}<input {...a} required maxlength="40" autocomplete="nickname" bind:value={form.display_name} />{/snippet}
      </Field>
      <label>{t('profile.language')}
        <select value={i18n.locale} onchange={(e) => setLocale((e.currentTarget as HTMLSelectElement).value as 'es' | 'gl')}>
          <option value="es">{t('lang.es')}</option><option value="gl">{t('lang.gl')}</option>
        </select>
      </label>
      <!-- only bots fill this in: it is not shown and not announced -->
      <div class="trap" aria-hidden="true">
        <label>Website<input tabindex="-1" autocomplete="off" bind:value={form.website} /></label>
      </div>
      <label class="check"><input type="checkbox" required bind:checked={form.adult} /><span>{t('auth.adult')}</span></label>
      <label class="check"><input type="checkbox" required bind:checked={form.accept_privacy} />
        <span>{t('join.accept_privacy')} (<a href="{base}/privacy" target="_blank">{t('legal.privacy')}</a>)</span></label>
      <button type="submit" disabled={busy || !form.adult || !form.accept_privacy}>{t('join.send')}</button>
    </form>
    <p class="small">{t('join.have_invite')} <a href="{base}{withNext('/login', next)}">{t('join.to_login')}</a></p>
  {/if}
</div>

<style>
  .sent h2 { margin: 0; }
  .sent p { margin: 0; }
  .trap { position: absolute; left: -10000px; width: 1px; height: 1px; overflow: hidden; }
</style>
