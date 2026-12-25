<script lang="ts">
  import BackLink from '$lib/components/BackLink.svelte';
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api } from '$lib/api';
  import RegisterForm from '$lib/components/RegisterForm.svelte';
  import ToneBadge from '$lib/components/ToneBadge.svelte';
  import type { Tone } from '$lib/types';
  import { askDoor, door } from '$lib/door.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { session } from '$lib/session.svelte';

  const code = page.params.code ?? '';
  let info = $state<{ invited_by: string | null; game_name: string | null; game_tone?: Tone | null } | null>(null);
  let invalid = $state(false);

  onMount(async () => {
    if (session.me) { goto(`${base}/`); return; }
    try {
      info = await api(`/invitations/${encodeURIComponent(code)}`);
    } catch {
      await askDoor();
      invalid = true;
    }
  });
</script>

<div class="narrow stack">
  {#if invalid}
    <div class="card stack">
      <p>{t('auth.invalid_invite')}</p>
      <a class="btn" href="{base}/{door.open ? 'register' : 'join'}">{t(door.open ? 'auth.create_account' : 'auth.ask_access')}</a>
      <a class="btn secondary" href="{base}/login">{t('auth.login')}</a>
    </div>
  {:else if info}
    <BackLink />
    <div class="center">
      <h1>{t('auth.register_title')}</h1>
      {#if info.invited_by}<p>{t('auth.invited_by', { name: info.invited_by })}</p>{/if}
      {#if info.game_name}<p class="muted">{t('auth.invited_to_game', { game: info.game_name })}</p>{#if info.game_tone}<ToneBadge tone={info.game_tone} />{/if}{/if}
    </div>
    <RegisterForm {code} />
  {:else}
    <p class="muted center">{t('common.loading')}</p>
  {/if}
</div>
