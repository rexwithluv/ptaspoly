<script lang="ts">
  /*
   * Your profile (v3), as your friends see it: who you are, your numbers and your last games, with
   * the way to change it, to share it as a picture and to hide parts. The form is in /profile/edit;
   * how the app works for you, in Settings (#111).
   */
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import { APP_NAME } from '$lib/brand';
  import BackLink from '$lib/components/BackLink.svelte';
  import CheckRow from '$lib/components/CheckRow.svelte';
  import DeedSheet from '$lib/components/DeedSheet.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import ProfileCards from '$lib/components/ProfileCards.svelte';
  import ProfileHead from '$lib/components/ProfileHead.svelte';
  import Sheet from '$lib/components/Sheet.svelte';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import type { Hideable, Profile } from '$lib/profile';
  import { setMe, type Me } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';

  /** sections that moved to Settings: old links (emails, help, bookmarks) still land in the right place */
  const MOVED = ['appearance', 'play', 'away', 'quiet', 'notifications', 'invite', 'security', 'data', 'language'];
  $effect(() => {
    // also when only the #… changes while already here
    const hash = page.url.hash;
    if (MOVED.includes(hash.replace(/^#p-/, ''))) goto(`${base}/settings${hash}`, { replaceState: true });
  });

  let data = $state<Profile | null>(null);
  let error = $state<string | null>(null);
  let sheet = $state<'share' | 'seen' | null>(null);
  onMount(() => {
    api<Profile>('/me/profile').then((d) => (data = d)).catch((err) => (error = errorMessage(err instanceof ApiError ? err.code : undefined)));
  });

  const PARTS: Hideable[] = ['numbers', 'games', 'medals'];
  let saving = $state(false);
  async function show(part: Hideable, on: boolean) {
    if (!data || saving) return;
    const before = data.hidden;
    data.hidden = PARTS.filter((k) => (k === part ? !on : before.includes(k)));
    saving = true;
    try {
      setMe(await api<Me>('/me', { method: 'PATCH', body: { profile_hidden: data.hidden } }));
      toast(t('profile.saved'), 'good');
    } catch (err) {
      data.hidden = before;
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
    } finally {
      saving = false;
    }
  }
</script>

<svelte:head><title>{t('profile.title')} · {APP_NAME}</title></svelte:head>

<div class="container stack profile">
  <BackLink />
  <ErrorBox message={error} />
  {#if data}
    <section class="card top" aria-label={t('profile.title')}>
      <ProfileHead who={data.person}>
        <a class="btn secondary" href="{base}/profile/edit">{t('profile.edit')}</a>
        <button type="button" class="secondary" aria-haspopup="dialog" onclick={() => (sheet = 'share')}><Icon name="share" /> {t('profile.share')}</button>
      </ProfileHead>
    </section>
    <button type="button" class="plain card seen" aria-haspopup="dialog" onclick={() => (sheet = 'seen')}>
      <Icon name="shield" size="1.4em" />
      <span class="txt"><strong>{t('profile.seen_by')}</strong><span class="small muted">{data.hidden.length ? t('profile.seen_by_hidden', { what: data.hidden.map((k) => t(`profile.part_short.${k}`)).reduce((a, b, i, all) => a + (i === all.length - 1 ? t('profile.and') : ', ') + b) }) : t('profile.seen_by_help')}</span></span>
      <Icon name="next" />
    </button>
    <ProfileCards bind:data />
  {/if}
</div>

{#if data && sheet === 'share'}
  <DeedSheet {data} onclose={() => (sheet = null)} />
{:else if data && sheet === 'seen'}
  <Sheet label={t('profile.seen_sheet')} onclose={() => (sheet = null)}>
    <div class="head">
      <h2>{t('profile.seen_sheet')}</h2>
      <button type="button" class="plain x" aria-label={t('common.close')} onclick={() => (sheet = null)}><Icon name="close" size="1.3em" /></button>
    </div>
    <p>{t('profile.seen_always')}</p>
    <div>
      {#each PARTS as k (k)}
        <CheckRow label={t(`profile.part.${k}`)} help={t(`profile.part_help.${k}`)} checked={!data.hidden.includes(k)} onchange={(on) => show(k, on)} />
      {/each}
    </div>
    <p class="small muted">{t('profile.seen_never')}</p>
  </Sheet>
{/if}

<style>
  .profile { max-width: 720px; }
  .top { padding: 0; overflow: hidden; }
  .top :global(.actions > *) { flex: 1; display: inline-flex; align-items: center; justify-content: center; gap: 8px; padding-inline: 8px; text-align: center; }
  .seen { display: flex; align-items: center; gap: 14px; width: 100%; min-height: 56px; padding: 12px 18px; text-align: left; color: var(--text); background: var(--surface-2); border-radius: var(--radius); }
  .seen > :global(svg) { flex: none; }
  .txt { flex: 1; min-width: 0; display: grid; gap: 1px; }
  .txt .small { font-weight: 400; }
  .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .head h2, .head ~ p { margin: 0; }
  .x { flex: none; width: 44px; height: 44px; margin: -8px -8px -8px 0; }
  @media (min-width: 900px) { .profile { max-width: 1000px; } }
</style>
