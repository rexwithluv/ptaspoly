<script lang="ts">
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { APP_NAME } from '$lib/brand';
  import BackLink from '$lib/components/BackLink.svelte';
  import RegisterForm from '$lib/components/RegisterForm.svelte';
  import { askDoor } from '$lib/door.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { nextOf, placeOf, withNext } from '$lib/next';
  import { session } from '$lib/session.svelte';

  /* Anybody can create an account (v3). With the registration closed, this is the waiting list (#27). */
  let ready = $state(false);
  const next = $derived(nextOf(page.url, base));
  const place = $derived(placeOf(next, base));
  // once it is known who is here (the account created in this page goes on to the welcome)
  let asked = false;
  $effect(() => {
    if (!session.loaded || asked) return;
    asked = true;
    if (session.me) { goto(next ?? `${base}/`, { replaceState: true }); return; }
    askDoor().then((open) => {
      if (open) ready = true;
      else goto(`${base}${withNext('/join', next)}`, { replaceState: true });
    });
  });
</script>

<svelte:head><title>{t('auth.new_account')} · {APP_NAME}</title></svelte:head>

<div class="narrow stack">
  <BackLink />
  <h1>{t('auth.new_account')}</h1>
  {#if ready}
    <p class="muted">{t(place ? `auth.then_${place}` : 'auth.new_account_intro')}</p>
    <RegisterForm {next} />
    <p class="small">{t('auth.have_account')} <a href="{base}{withNext('/login', next)}">{t('join.to_login')}</a></p>
  {:else}
    <p class="muted loading">{t('common.loading')}</p>
  {/if}
</div>
