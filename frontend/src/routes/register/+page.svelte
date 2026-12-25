<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { APP_NAME } from '$lib/brand';
  import BackLink from '$lib/components/BackLink.svelte';
  import RegisterForm from '$lib/components/RegisterForm.svelte';
  import { askDoor } from '$lib/door.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { session } from '$lib/session.svelte';

  /* Anybody can create an account (v3). With the registration closed, this is the waiting list (#27). */
  let ready = $state(false);
  onMount(async () => {
    if (session.me) { goto(`${base}/`, { replaceState: true }); return; }
    if (await askDoor()) ready = true;
    else goto(`${base}/join`, { replaceState: true });
  });
</script>

<svelte:head><title>{t('auth.new_account')} · {APP_NAME}</title></svelte:head>

<div class="narrow stack">
  <BackLink />
  <h1>{t('auth.new_account')}</h1>
  {#if ready}
    <p class="muted">{t('auth.new_account_intro')}</p>
    <RegisterForm />
    <p class="small">{t('auth.have_account')} <a href="{base}/login">{t('join.to_login')}</a></p>
  {:else}
    <p class="muted">{t('common.loading')}</p>
  {/if}
</div>
