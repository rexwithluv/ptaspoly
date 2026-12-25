<script lang="ts">
  /* A friend's profile (v3). Only friends get in: for anyone else there is nobody here. */
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import { APP_NAME } from '$lib/brand';
  import BackLink from '$lib/components/BackLink.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import ProfileCards from '$lib/components/ProfileCards.svelte';
  import ProfileHead from '$lib/components/ProfileHead.svelte';
  import ReportSheet from '$lib/components/ReportSheet.svelte';
  import { askConfirm } from '$lib/confirm.svelte';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import type { Profile } from '$lib/profile';
  import { toast } from '$lib/toast.svelte';

  let data = $state<Profile | null>(null);
  let error = $state<string | null>(null);
  const message = (err: unknown) => {
    const code = err instanceof ApiError ? err.code : undefined;
    return code === 'person_not_found' ? t('profile.not_friends') : errorMessage(code);
  };
  $effect(() => {
    const id = page.params.id;
    data = null;
    error = null;
    let gone = false;
    api<Profile>(`/friends/${encodeURIComponent(id ?? '')}/profile`).then((d) => { if (!gone) data = d; }).catch((err) => { if (!gone) error = message(err); });
    return () => { gone = true; };
  });

  let open = $state(false);
  let box = $state<HTMLElement | null>(null);
  let button = $state<HTMLButtonElement | null>(null);
  let reporting = $state(false);
  function keys(e: KeyboardEvent) {
    if (e.key === 'Escape' && open) { open = false; button?.focus(); }
  }
  function outside(e: PointerEvent) {
    if (open && box && !box.contains(e.target as Node)) open = false;
  }
  /** something that ends the friendship, and with it this page */
  async function leave(title: string, body: string, confirm: string, path: string, method: string) {
    open = false;
    button?.focus();
    if (!(await askConfirm({ title, body, confirm, danger: true }))) return;
    try {
      await api(path, { method });
      toast(t('friends.done'));
      goto(`${base}/friends`, { replaceState: true });
    } catch (err) {
      toast(message(err), 'error');
    }
  }
</script>

<svelte:window onkeydown={keys} onpointerdown={outside} />
<svelte:head><title>{data ? t('profile.of', { name: data.person.name }) : t('nav.profile')} · {APP_NAME}</title></svelte:head>

<div class="container stack profile">
  <BackLink />
  <ErrorBox message={error} />
  {#if data}
    {@const p = data.person}
    <section class="card top" aria-label={t('profile.of', { name: p.name })}>
      <ProfileHead who={p}>
        <a class="btn challenge" href="{base}/games/new?friend={p.id}"><Icon name="dice" /> {t('profile.challenge')}</a>
        <span class="more-wrap" bind:this={box}>
          <button type="button" class="secondary icon-only" bind:this={button} aria-expanded={open} aria-controls="profile-menu" aria-label={t('friends.more_named', { name: p.name })} onclick={() => (open = !open)}><Icon name="more" /></button>
          <ul class="menu card" id="profile-menu" hidden={!open}>
            <li><button type="button" class="plain" onclick={() => leave(t('friends.remove_title', { name: p.name }), t('friends.remove_body'), t('friends.menu.remove'), `/friends/${data?.friendship_id}`, 'DELETE')}><Icon name="back" /> {t('friends.menu.remove')}</button></li>
            <li><button type="button" class="plain danger-text" onclick={() => leave(t('friends.block_title', { name: p.name }), t('friends.block_body'), t('friends.menu.block'), `/friends/blocks?user_id=${p.id}`, 'POST')}><Icon name="shield" /> {t('friends.menu.block')}</button></li>
            <li><button type="button" class="plain" onclick={() => { open = false; button?.focus(); reporting = true; }}><Icon name="flag" /> {t('friends.menu.report')}</button></li>
          </ul>
        </span>
      </ProfileHead>
    </section>
    <ProfileCards bind:data />
  {/if}
</div>

{#if data && reporting}
  <ReportSheet target={{ kind: 'user', id: data.person.id, name: data.person.name, block: { userId: data.person.id } }}
    onclose={() => (reporting = false)} ondone={(r) => { if (r.blocked) goto(`${base}/friends`, { replaceState: true }); }} />
{/if}

<style>
  .profile { max-width: 720px; }
  .top { padding: 0; }
  /* the menu hangs out of the card, so it is the cover that keeps the round corners */
  .top :global(.cover) { border-radius: calc(var(--radius) - 2px) calc(var(--radius) - 2px) 0 0; }
  .challenge { flex: 1; display: inline-flex; align-items: center; justify-content: center; gap: 8px; }
  .more-wrap { position: relative; display: inline-flex; }
  .menu { position: absolute; right: 0; top: calc(100% + 6px); z-index: 6; width: max-content; max-width: 78vw; margin: 0; padding: 6px; list-style: none; }
  .menu[hidden] { display: none; }
  .menu button { display: flex; align-items: center; justify-content: flex-start; gap: 10px; width: 100%; min-height: 44px; padding: 8px 12px; text-align: left; color: var(--text); }
  .menu .danger-text { color: var(--bad); }
  @media (min-width: 900px) { .profile { max-width: 1000px; } }
</style>
