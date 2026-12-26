<script lang="ts">
  /*
   * The account menu (#111): your token and name, top right, opening Profile, Achievements, Settings,
   * How to play, Friends (inside a game, with the requests waiting), Administration (admins only) and Sign out. A disclosure button with a list of links:
   * Escape closes it and gives the focus back, tapping outside or navigating closes it.
   */
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { t } from '$lib/i18n/index.svelte';
  import { session } from '$lib/session.svelte';
  import Icon from './Icon.svelte';
  import Piece from './Piece.svelte';

  // inside a game the bar has no sections: there «Amigas» and its requests waiting live in this menu
  let { onlogout, friends = false }: { onlogout: () => void; friends?: boolean } = $props();
  let open = $state(false);
  let button = $state<HTMLButtonElement | null>(null);
  let box = $state<HTMLDivElement | null>(null);
  const me = $derived(session.me);
  const here = (path: string) => page.url.pathname.startsWith(base + path);

  // navigating closes it
  $effect(() => {
    void page.url.pathname;
    open = false;
  });

  function keys(e: KeyboardEvent) {
    if (e.key === 'Escape' && open) {
      open = false;
      button?.focus();
    }
  }
  function outside(e: PointerEvent) {
    if (open && box && !box.contains(e.target as Node)) open = false;
  }
</script>

<svelte:window onkeydown={keys} onpointerdown={outside} />

{#if me}
  <div class="account" bind:this={box}>
    <!-- named by what it shows (WCAG 2.5.3): "Ana, menú de tu cuenta" -->
    <button bind:this={button} class="plain who" aria-expanded={open} aria-controls="account-menu" onclick={() => (open = !open)}>
      <span aria-hidden="true" class="token"><Piece piece={me.piece} color={me.avatar_color} size={30} ring />{#if (friends && me.friend_requests) || me.admin_waiting}<i class="dot"></i>{/if}</span>
      <span class="name">{me.display_name}</span><span class="vh">{#if friends && me.friend_requests}, {t('friends.unanswered', { n: me.friend_requests })}{/if}{#if me.admin_waiting}, {t('account.admin_waiting', { n: me.admin_waiting })}{/if}, {t('account.menu')}</span>
      <span class="caret" aria-hidden="true">▾</span>
    </button>
    <ul id="account-menu" class="menu card" hidden={!open}>
      <li><a href="{base}/profile" aria-current={here('/profile') ? 'page' : undefined}>{t('nav.profile')}</a></li>
      <li><a href="{base}/achievements" aria-current={here('/achievements') ? 'page' : undefined}>{t('nav.achievements')}{#if me.to_claim}<span class="new">{me.to_claim}<span class="vh"> {t('ach.to_claim')}</span></span>{/if}</a></li>
      {#if friends}
        <li><a href="{base}/friends" aria-current={here('/friends') ? 'page' : undefined}>{t('nav.friends')}{#if me.friend_requests}<span class="new">{me.friend_requests}<span class="vh"> {t('friends.unanswered', { n: me.friend_requests })}</span></span>{/if}</a></li>
      {/if}
      <li><a href="{base}/settings" aria-current={here('/settings') ? 'page' : undefined}>{t('nav.settings')}</a></li>
      <li><a href="{base}/help" aria-current={here('/help') ? 'page' : undefined}>{t('nav.help')}</a></li>
      <li><a href="{base}/feedback" aria-current={here('/feedback') ? 'page' : undefined}>{t('feedback.title')}{#if me.feedback_replies}<span class="new">{t('news.new')}</span>{/if}</a></li>
      <!-- «Novedades» (#62) shows up here only while a version is unread; the release notes are always in the footer -->
      {#if me.news.length}
        <li><a href="{base}/news" aria-current={here('/news') ? 'page' : undefined}>{t('news.title')}<span class="new">{t('news.new')}</span></a></li>
      {/if}
      {#if me.is_admin}
        <li><a href="{base}/admin" aria-current={here('/admin') ? 'page' : undefined}>{t('admin.title')}{#if me.admin_waiting}<span class="new">{me.admin_waiting}<span class="vh"> {t('admin.waiting')}</span></span>{/if}</a></li>
      {/if}
      <li class="sep"><button class="quiet danger out" onclick={() => { open = false; onlogout(); }}><Icon name="alert" />{t('nav.logout')}</button></li>
    </ul>
  </div>
{/if}

<style>
  .account { position: relative; }
  .who { display: flex; align-items: center; gap: 6px; min-height: 44px; padding: 2px 6px 2px 2px; border-radius: var(--radius-choice); color: var(--text); background: transparent; font-weight: 700; box-shadow: none; }
  .who[aria-expanded='true'] { background: var(--surface-2); }
  .name { max-width: 10em; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .caret { font-size: 0.8em; }
  .menu {
    position: absolute; right: 0; top: calc(100% + 6px); z-index: 20; min-width: 200px;
    list-style: none; margin: 0; padding: 6px; display: grid; gap: 2px; box-shadow: var(--shadow, 0 8px 24px rgb(0 0 0 / 0.18));
  }
  .menu[hidden] { display: none; }
  .menu a {
    display: flex; align-items: center; justify-content: flex-start; width: 100%; min-height: 44px; padding: 8px 12px; border-radius: var(--radius-sm);
    color: var(--text); text-decoration: none; font-weight: 700; text-align: left; background: transparent; box-shadow: none;
  }
  .menu a:hover { background: var(--surface-2); }
  /* signing out: a red quiet button across the menu, set apart from the pages above */
  .out { width: 100%; justify-content: flex-start; }
  .menu a[aria-current='page'] { color: var(--primary); }
  .new { margin-left: 8px; padding: 0 8px; border-radius: var(--radius-tag); background: var(--accent); color: var(--accent-ink); font-size: 0.75rem; font-weight: 800; }
  .sep { border-top: 1px solid var(--line); margin-top: 4px; padding-top: 4px; }
  .token { display: inline-flex; position: relative; }
  /* a request waiting (#26), or something for the administration: a dot on your token, read out in the button's name */
  .dot { position: absolute; top: -1px; right: -1px; width: 11px; height: 11px; border-radius: 50%; background: var(--accent); border: 2px solid var(--bg); }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  /* on a phone the token alone: the name is still read out */
  @media (max-width: 560px) {
    .name { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  }
</style>
