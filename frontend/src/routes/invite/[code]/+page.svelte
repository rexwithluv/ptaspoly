<script lang="ts">
  import BackLink from '$lib/components/BackLink.svelte';
  import NickField from '$lib/components/NickField.svelte';
  import PasswordMeter from '$lib/components/PasswordMeter.svelte';
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import ToneBadge from '$lib/components/ToneBadge.svelte';
  import type { Tone } from '$lib/types';
  import Piece from '$lib/components/Piece.svelte';
  import { errorMessage, i18n, setLocale, setReaderAddress, t } from '$lib/i18n/index.svelte';
  import { session, setMe } from '$lib/session.svelte';

  const PIECES = ['octopus', 'empanada', 'bagpipe', 'scallop', 'umbrella', 'granary'];
  const code = page.params.code ?? '';
  let info = $state<{ invited_by: string | null; game_name: string | null; game_tone?: Tone | null } | null>(null);
  let invalid = $state(false);
  let form = $state({
    email: '', password: '', display_name: '', piece: 'octopus', accept_legal: false, adult: false,
    address: 'n' as 'f' | 'm' | 'n', pronouns: '', username: ''
  });
  /* the page already speaks the way you pick (#74) */
  $effect(() => setReaderAddress(form.address));
  /** the @nick the server will make up from the name when the field is left empty */
  const nickHint = $derived(form.display_name.normalize('NFKD').replace(/[^\x00-\x7f]/g, '').toLowerCase().replace(/[^a-z0-9_]/g, '').slice(0, 16));
  let error = $state<string | null>(null);
  let busy = $state(false);

  onMount(async () => {
    if (session.me) { goto(`${base}/`); return; }
    try {
      info = await api(`/invitations/${encodeURIComponent(code)}`);
    } catch {
      invalid = true;
    }
  });

  async function submit(e: SubmitEvent) {
    e.preventDefault();
    busy = true;
    error = null;
    try {
      const r = await api('/auth/register', { method: 'POST', body: { ...form, code, locale: i18n.locale } });
      setMe(r.user);
      goto(r.game_id ? `${base}/welcome?next=${encodeURIComponent(`${base}/games/${r.game_id}`)}` : `${base}/welcome`);
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
    } finally {
      busy = false;
    }
  }
</script>

<div class="narrow stack">
  {#if invalid}
    <div class="card stack">
      <p>{t('auth.invalid_invite')}</p>
      <a class="btn secondary" href="{base}/login">{t('auth.login')}</a>
    </div>
  {:else if info}
    <BackLink />
    <div class="center">
      <h1>{t('auth.register_title')}</h1>
      {#if info.invited_by}<p>{t('auth.invited_by', { name: info.invited_by })}</p>{/if}
      {#if info.game_name}<p class="muted">{t('auth.invited_to_game', { game: info.game_name })}</p>{#if info.game_tone}<ToneBadge tone={info.game_tone} />{/if}{/if}
    </div>
    <form class="card stack" onsubmit={submit}>
      <ErrorBox message={error} />
      <label>{t('auth.display_name')}<input required maxlength="40" autocomplete="nickname" bind:value={form.display_name} /></label>
      <fieldset class="address">
        <legend>{t('profile.address')}</legend>
        {#each ['f', 'm', 'n'] as const as a (a)}
          <label class="radio"><input type="radio" name="address" value={a} bind:group={form.address} /> {t(`profile.address_${a}`)}</label>
        {/each}
      </fieldset>
      <NickField bind:value={form.username} help={t('auth.username_help')} placeholder={nickHint} id="register-nick" />
      <label>{t('profile.pronouns')}<input maxlength="20" aria-describedby="pron-help" bind:value={form.pronouns} />
        <span class="muted small" id="pron-help">{t('profile.pronouns_help')}</span></label>
      <label>{t('auth.email')}<input type="email" required autocomplete="email" bind:value={form.email} /></label>
      <label>{t('auth.password')}<input type="password" required minlength="10" autocomplete="new-password" bind:value={form.password} />
        <span class="muted small">{t('auth.password_hint')}</span><PasswordMeter password={form.password} /></label>
      <fieldset class="pieces">
        <legend>{t('auth.piece')}</legend>
        {#each PIECES as p}
          <label class="piece" class:on={form.piece === p}>
            <input type="radio" name="piece" value={p} bind:group={form.piece} />
            <Piece piece={p} size={40} /><span class="small">{t(`piece.${p}`)}</span>
          </label>
        {/each}
      </fieldset>
      <label>{t('profile.language')}
        <select value={i18n.locale} onchange={(e) => setLocale((e.currentTarget as HTMLSelectElement).value as 'es' | 'gl')}>
          <option value="es">{t('lang.es')}</option><option value="gl">{t('lang.gl')}</option>
        </select>
      </label>
      <label class="check"><input type="checkbox" required bind:checked={form.adult} /><span>{t('auth.adult')}</span></label>
      <label class="check"><input type="checkbox" required bind:checked={form.accept_legal} />
        <span>{t('auth.accept_legal')} (<a href="{base}/terms" target="_blank">{t('legal.terms')}</a>,
        <a href="{base}/privacy" target="_blank">{t('legal.privacy')}</a>)</span></label>
      <button type="submit" disabled={busy || !form.accept_legal || !form.adult}>{t('auth.create_account')}</button>
    </form>
  {:else}
    <p class="muted center">{t('common.loading')}</p>
  {/if}
</div>

<style>
  .pieces { border: none; padding: 0; margin: 0; display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .pieces legend { font-weight: 700; font-size: 0.9rem; margin-bottom: 6px; }
  .piece { position: relative; display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 8px; border-radius: var(--radius); border: 2px solid transparent; cursor: pointer; font-weight: 400; }
  .piece.on { border-color: var(--accent); background: var(--surface-2); font-weight: 800; }
  .piece input { position: absolute; opacity: 0; pointer-events: none; }
  .address { border: none; padding: 0; margin: 0; display: grid; gap: 4px; }
  .address legend { font-weight: 700; font-size: 0.9rem; margin-bottom: 4px; }
  .radio { display: flex; align-items: center; gap: 8px; min-height: 32px; font-weight: 400; }
  label > .small { display: block; font-weight: 400; margin-top: 4px; }
</style>
