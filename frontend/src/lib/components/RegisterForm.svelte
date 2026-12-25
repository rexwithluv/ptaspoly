<script lang="ts">
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { api } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Field from '$lib/components/Field.svelte';
  import NickField from '$lib/components/NickField.svelte';
  import PasswordMeter from '$lib/components/PasswordMeter.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import PasswordField from '$lib/components/PasswordField.svelte';
  import { typed } from '$lib/door.svelte';
  import { FormErrors } from '$lib/form-errors.svelte';
  import { i18n, setReaderAddress, t } from '$lib/i18n/index.svelte';
  import { withNext } from '$lib/next';
  import { setMe } from '$lib/session.svelte';

  /** The form of a new account: with the code of an invitation, or without it while the registration is open. */
  let { code = null, next = null }: { code?: string | null; next?: string | null } = $props();

  const PIECES = ['octopus', 'empanada', 'bagpipe', 'scallop', 'umbrella', 'granary'];
  let form = $state({
    password: '', display_name: '', piece: 'octopus', accept_legal: false, adult: false,
    address: 'n' as 'f' | 'm' | 'n', pronouns: '', username: '', website: ''
  });
  /* the page already speaks the way you pick (#74) */
  $effect(() => setReaderAddress(form.address));
  /** the @nick the server will make up from the name when the field is left empty */
  const nickHint = $derived(form.display_name.normalize('NFKD').replace(/[^\x00-\x7f]/g, '').toLowerCase().replace(/[^a-z0-9_]/g, '').slice(0, 16));
  const errors = new FormErrors(['display_name', 'email', 'password', 'username']);
  let more = $state(false);
  let busy = $state(false);
  let el = $state<HTMLFormElement | null>(null);

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    busy = true;
    errors.clear();
    try {
      const r = await api('/auth/register', { method: 'POST', body: { ...form, email: typed.email, ...(code ? { code } : {}), locale: i18n.locale } });
      setMe(r.user);
      typed.email = '';
      goto(`${base}${withNext('/welcome', r.game_id ? `${base}/games/${r.game_id}` : next)}`, { replaceState: true });
    } catch (err) {
      await errors.show(err, el);
      if (errors.field === 'username') more = true;
    } finally {
      busy = false;
    }
  }
</script>

<form class="card stack" onsubmit={submit} bind:this={el}>
  <ErrorBox message={errors.top} />
  <Field label={t('auth.display_name')} help={t('auth.name_help')} error={errors.of('display_name')}>
    {#snippet children(a)}<input {...a} required maxlength="40" autocomplete="nickname" bind:value={form.display_name} />{/snippet}
  </Field>
  <Field label={t('auth.email')} error={errors.of('email')}>
    {#snippet children(a)}<input {...a} type="email" required maxlength="254" autocomplete="email" bind:value={typed.email} />{/snippet}
  </Field>
  <PasswordField label={t('auth.password')} help={t('auth.password_hint')} error={errors.of('password')}
    required minlength={10} autocomplete="new-password" bind:value={form.password}>
    {#snippet after()}<PasswordMeter password={form.password} />{/snippet}
  </PasswordField>
  <fieldset class="address">
    <legend>{t('profile.address')}</legend>
    {#each ['f', 'm', 'n'] as const as a (a)}
      <label class="radio"><input type="radio" name="address" value={a} bind:group={form.address} /> {t(`profile.address_${a}`)}</label>
    {/each}
  </fieldset>
  <fieldset class="pieces">
    <legend>{t('auth.piece')}</legend>
    {#each PIECES as p}
      <label class="piece" class:on={form.piece === p}>
        <input type="radio" name="piece" value={p} bind:group={form.piece} />
        <Piece piece={p} size={40} /><span class="small">{t(`piece.${p}`)}</span>
      </label>
    {/each}
  </fieldset>
  <details bind:open={more}>
    <summary>{t('auth.more')}</summary>
    <div class="stack more">
      {#if errors.of('username')}<ErrorBox message={errors.of('username')} />{/if}
      <NickField bind:value={form.username} help={t('auth.username_help')} placeholder={nickHint} id="register-nick" />
      <Field label={t('profile.pronouns')} help={t('profile.pronouns_help')}>
        {#snippet children(a)}<input {...a} maxlength="20" bind:value={form.pronouns} />{/snippet}
      </Field>
    </div>
  </details>
  <!-- only bots fill this in: it is not shown and not announced -->
  <div class="trap" aria-hidden="true">
    <label>Website<input tabindex="-1" autocomplete="off" bind:value={form.website} /></label>
  </div>
  <label class="check"><input type="checkbox" required bind:checked={form.adult} /><span>{t('auth.adult')}</span></label>
  <label class="check"><input type="checkbox" required bind:checked={form.accept_legal} />
    <span>{t('auth.accept_legal')} (<a href="{base}/terms" target="_blank">{t('legal.terms')}</a>,
    <a href="{base}/privacy" target="_blank">{t('legal.privacy')}</a>)</span></label>
  <button type="submit" disabled={busy || !form.accept_legal || !form.adult}>{t('auth.create_account')}</button>
</form>

<style>
  .pieces { border: none; padding: 0; margin: 0; display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .pieces legend { font-weight: 700; font-size: 0.9rem; margin-bottom: 6px; }
  .piece { position: relative; display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 8px; border-radius: var(--radius); border: 2px solid transparent; cursor: pointer; font-weight: 400; }
  .piece.on { border-color: var(--accent); background: var(--surface-2); font-weight: 800; }
  .piece input { position: absolute; opacity: 0; pointer-events: none; }
  .piece:has(input:focus-visible) { outline: 2px solid var(--focus); outline-offset: 2px; }
  .address { border: none; padding: 0; margin: 0; display: grid; gap: 4px; }
  .address legend { font-weight: 700; font-size: 0.9rem; margin-bottom: 4px; }
  .radio { display: flex; align-items: center; gap: 8px; min-height: 32px; font-weight: 400; }
  details { border-block: 1px solid var(--line); }
  summary { min-height: 44px; display: list-item; align-content: center; font-weight: 700; font-size: 0.9rem; cursor: pointer; }
  .more { padding-bottom: 12px; }
  .address, .pieces { margin-top: 4px; }
  .trap { position: absolute; left: -10000px; width: 1px; height: 1px; overflow: hidden; }
</style>
