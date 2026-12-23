<script lang="ts">
  /*
   * Profile (#111): who you are and what the others see. How the app works for you (appearance,
   * notices, security, your data…) lives in Settings, /settings.
   */
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import BackLink from '$lib/components/BackLink.svelte';
  import { APP_NAME } from '$lib/brand';
  import { PALETTE_SHOWN, PLAYER_PALETTE } from '$lib/colors';
  import { api, ApiError } from '$lib/api';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import NickField from '$lib/components/NickField.svelte';
  import Piece, { PIECES } from '$lib/components/Piece.svelte';
  import { errorMessage, loc, t } from '$lib/i18n/index.svelte';
  import { normalizeNick } from '$lib/nick';
  import { session, setMe } from '$lib/session.svelte';

  /** sections that moved to Settings: old links (emails, help, bookmarks) still land in the right place */
  const MOVED = ['appearance', 'play', 'away', 'quiet', 'notifications', 'invite', 'security', 'data', 'language'];
  const me = session.me!;
  let profile = $state({
    display_name: me.display_name, piece: me.piece, avatar_color: me.avatar_color,
    username: me.username ?? me.username_suggestion ?? '', pronouns: me.pronouns ?? '', address: me.address ?? 'n'
  });
  let msg = $state<string | null>(null);
  let error = $state<string | null>(null);

  type Stats = { games: { played: number; active: number; finished: number; won: number }; rent: { total: number; week: number };
    best_square: { name: Record<string, string>; amount: number } | null; on_time_streak: number };
  let stats = $state<Stats | null>(null);
  // also when only the #… changes while already here
  $effect(() => {
    const hash = page.url.hash;
    if (MOVED.includes(hash.replace(/^#p-/, ''))) goto(`${base}/settings${hash}`, { replaceState: true });
  });
  onMount(() => {
    api<Stats>('/me/stats').then((s) => (stats = s)).catch(() => {});
  });

  async function run(fn: () => Promise<unknown>, ok?: string) {
    error = null; msg = null;
    try { await fn(); if (ok) msg = t(ok); }
    catch (err) { error = errorMessage(err instanceof ApiError ? err.code : undefined); }
  }
  const saveProfile = () => run(async () => {
    const updated = await api('/me', { method: 'PATCH', body: { ...profile, username: normalizeNick(profile.username) || undefined } });
    setMe(updated);
    profile.username = updated.username ?? profile.username;
  }, 'profile.saved');
  /** how your row looks in a game's players list, live while you edit */
  const seenNick = $derived(normalizeNick(profile.username));
</script>

<svelte:head><title>{t('profile.title')} · {APP_NAME}</title></svelte:head>

<div class="container stack profile">
  <BackLink />
  <h1>{t('profile.title')}</h1>
  <p class="muted">{t('profile.intro')} <a href="{base}/settings">{t('nav.settings')}</a>.</p>
  <ErrorBox message={error} />
  {#if msg}<div class="notice">{msg}</div>{/if}

  <!-- a computer: what you edit on the left, how others see you on the right -->
  <div class="cols stack">
  <section class="card stack" id="p-basics">
    <h2>{t('profile.basics')}</h2>
    <label>{t('auth.display_name')}<input maxlength="40" bind:value={profile.display_name} /></label>
    <NickField bind:value={profile.username} current={me.username} help={t('profile.username_help')} id="profile-nick" />
    <fieldset class="address">
      <legend>{t('profile.address')}</legend>
      {#each ['f', 'm', 'n'] as const as a (a)}
        <label class="radio"><input type="radio" name="address" value={a} bind:group={profile.address} /> {t(`profile.address_${a}`)}</label>
      {/each}
      <span class="small muted">{t('profile.address_help')}</span>
    </fieldset>
    <label>{t('profile.pronouns')}<input maxlength="20" aria-describedby="pronouns-help" bind:value={profile.pronouns} />
      <span class="small muted" id="pronouns-help">{t('profile.pronouns_help')}</span>
    </label>
    <div class="pieces" role="radiogroup" aria-label={t('auth.piece')}>
      {#each PIECES as p}
        <button type="button" role="radio" aria-checked={profile.piece === p} class="piecebtn plain" class:on={profile.piece === p} onclick={() => (profile.piece = p)}>
          <Piece piece={p} color={profile.avatar_color} size={36} ring />
          <span class="small">{t(`piece.${p}`)}</span>
        </button>
      {/each}
    </div>
    <fieldset class="colors">
      <legend>{t('profile.color')}</legend>
      <div class="swatches">
        {#each PALETTE_SHOWN as { color: c, name } (c)}
          <label class="swatch" style="--c: {c}" title={t(name)}>
            <input type="radio" name="color" value={c} bind:group={profile.avatar_color} aria-label={t(name)} />
          </label>
        {/each}
        <label class="swatch other" class:chosen={!(PLAYER_PALETTE as readonly string[]).includes(profile.avatar_color)}>{t('profile.color_other')}<input type="color" bind:value={profile.avatar_color} /></label>
      </div>
      <span class="small muted">{t('profile.color_help')}</span>
    </fieldset>
    <button onclick={saveProfile}>{t('common.save')}</button>
  </section>

  <div class="aside stack">
  <section class="card stack" id="p-seen">
    <h2>{t('profile.seen_title')}</h2>
    <p class="muted small">{t('profile.seen_help')}</p>
    <div class="seen" aria-label={t('profile.seen_title')}>
      <Piece piece={profile.piece} color={profile.avatar_color} size={30} ring />
      <span>{profile.display_name || me.display_name}{#if profile.pronouns.trim()}<span class="muted small">{' · '}{profile.pronouns.trim()}</span>{/if}{#if seenNick}<span class="muted small">{' · '}@{seenNick}</span>{/if}</span>
    </div>
  </section>

  <section class="card stack" id="p-stats">
    <h2>{t('stats.title')}</h2>
    {#if stats}
      {#if stats.games.played === 0}
        <p>{t('stats.none')}</p>
      {:else}
        <ul class="facts">
          <li>{t('stats.games', stats.games)}</li>
          {#if stats.games.finished}<li>{t('stats.wins', stats.games)}</li>{/if}
          <li>{t('stats.rent', stats.rent)}</li>
          {#if stats.best_square}<li>{t('stats.best', { name: loc(stats.best_square.name), amount: stats.best_square.amount })}</li>{/if}
          {#if stats.on_time_streak}<li>{t('stats.streak', { n: stats.on_time_streak })}</li>{/if}
        </ul>
      {/if}
    {/if}
  </section>
  </div>
  </div>
</div>

<style>
  section[id] { scroll-margin-top: 80px; }
  .profile { max-width: 720px; }
  @media (min-width: 1000px) {
    .profile { max-width: 1140px; }
    .cols { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr); gap: 20px; align-items: start; }
    .cols.stack > * + * { margin-top: 0; }
    .aside { position: sticky; top: calc(var(--top-chrome, 64px) + 12px); }
  }
  .pieces { display: grid; grid-template-columns: repeat(auto-fill, minmax(76px, 1fr)); gap: 6px; }
  .piecebtn { display: grid; justify-items: center; gap: 4px; padding: 8px 4px; border-radius: var(--radius); border: 2px solid transparent; color: var(--text); background: transparent; }
  .piecebtn.on { border-color: var(--accent); background: var(--surface-2); font-weight: 800; }
  fieldset.address { border: 0; padding: 0; margin: 0; display: grid; gap: 6px; }
  fieldset.address legend { font-weight: 700; padding: 0; margin-bottom: 4px; }
  .radio { display: flex; align-items: center; gap: 8px; min-height: 32px; font-weight: 400; }
  fieldset.colors { border: 0; padding: 0; margin: 0; display: grid; gap: 6px; }
  fieldset.colors legend { font-weight: 700; padding: 0; margin-bottom: 4px; }
  .swatches { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .swatch { position: relative; width: 44px; height: 44px; border-radius: 50%; background: var(--c); border: 3px solid var(--surface); box-shadow: 0 0 0 2px var(--text); cursor: pointer; }
  .swatch input[type='radio'] { position: absolute; inset: 0; opacity: 0; margin: 0; cursor: pointer; }
  .swatch:has(input:checked) { box-shadow: 0 0 0 2px var(--text), 0 0 0 5px var(--primary); }
  .swatch:has(input:focus-visible) { outline: 3px solid var(--primary); outline-offset: 4px; }
  .swatch.other { width: auto; border-radius: 14px; padding: 0 5px 0 14px; display: flex; align-items: center; gap: 8px; background: var(--surface); font-weight: 700; font-size: 0.9rem; }
  /* the native colour input, drawn as one more round swatch that fits inside the pill */
  .swatch.other input {
    appearance: none; -webkit-appearance: none; box-sizing: border-box;
    flex: none; width: 30px; height: 30px; min-width: 0; min-height: 0; margin: 0; padding: 0;
    border: 2px solid var(--text); border-radius: 8px; background: none; overflow: hidden; cursor: pointer;
  }
  .swatch.other input::-webkit-color-swatch-wrapper { padding: 0; }
  .swatch.other input::-webkit-color-swatch { border: 0; border-radius: 6px; }
  .swatch.other input::-moz-color-swatch { border: 0; border-radius: 6px; }
  .swatch.other.chosen { box-shadow: 0 0 0 2px var(--text), 0 0 0 5px var(--primary); }
  .swatch.other:has(input:focus-visible) { outline: 3px solid var(--primary); outline-offset: 4px; }
  label > .small.muted { font-weight: 400; display: block; margin-top: 4px; }
  .seen { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface); overflow-wrap: anywhere; }
  .facts { margin: 0; padding-left: 1.2em; display: grid; gap: 6px; font-size: 1.05rem; line-height: 1.4; }
</style>
