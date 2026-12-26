<script lang="ts">
  import { APP_NAME } from '$lib/brand';
  import BackLink from '$lib/components/BackLink.svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api } from '$lib/api';
  import RegisterForm from '$lib/components/RegisterForm.svelte';
  import ToneBadge from '$lib/components/ToneBadge.svelte';
  import type { Tone } from '$lib/types';
  import { askDoor, door } from '$lib/door.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { withNext } from '$lib/next';
  import { session } from '$lib/session.svelte';

  const code = page.params.code ?? '';
  let info = $state<{ invited_by: string | null; game_name: string | null; game_tone?: Tone | null } | null>(null);
  let invalid = $state(false);

  // whoever has an account signs in and comes back here, now to be taken to the room
  const back = $derived(withNext('/login', page.url.pathname));
  let asked = false;
  $effect(() => {
    if (!session.loaded || asked) return;
    asked = true;
    look(!!session.me);
  });
  async function look(signedIn: boolean) {
    try {
      const found = await api(`/invitations/${encodeURIComponent(code)}`);
      if (signedIn) await goto(`${base}/${found.game_id ? `games/${found.game_id}` : ''}`, { replaceState: true });
      else info = found;
    } catch {
      await askDoor();
      invalid = true;
    }
  }
</script>

<svelte:head><title>{t('auth.register_title')} · {APP_NAME}</title></svelte:head>

<div class="narrow stack">
  {#if invalid}
    <div class="card stack">
      <h1>{t('auth.register_title')}</h1>
      <p>{t('auth.invalid_invite')}</p>
      {#if session.me}<a class="btn" href="{base}/games">{t('welcome.continue')}</a>{:else}
      <div class="row wrap">
      <a class="btn" href="{base}/{door.open ? 'register' : 'join'}">{t(door.open ? 'auth.create_account' : 'auth.ask_access')}</a>
      <a class="btn secondary" href="{base}/login">{t('auth.login')}</a>
      </div>
      {/if}
    </div>
  {:else if info}
    <BackLink />
    <div class="center">
      <h1>{t('auth.register_title')}</h1>
      {#if info.invited_by}<p>{t('auth.invited_by', { name: info.invited_by })}</p>{/if}
      {#if info.game_name}<p class="muted">{t('auth.invited_to_game', { game: info.game_name })}</p>{#if info.game_tone}<ToneBadge tone={info.game_tone} />{/if}{/if}
    </div>
    <div class="have"><span>{t('auth.have_account')}</span><a class="btn secondary" href="{base}{back}">{t('auth.login')}</a></div>
    <RegisterForm {code} />
  {:else}
    <p class="muted center loading">{t('common.loading')}</p>
  {/if}
</div>

<style>
  .have { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 8px 14px; }
  .have .btn { margin: 0; }
</style>
