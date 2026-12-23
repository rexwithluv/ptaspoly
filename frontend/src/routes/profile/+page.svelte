<script lang="ts">
  /*
   * Profile (#111): who you are and what the others see. How the app works for you (appearance,
   * notices, security, your data…) lives in Settings, /settings.
   * A phone fits it in one screen: each thing in its row, which opens its own sheet. A computer has
   * room for the whole of it, with how you look on the left, live, and one bar to save.
   */
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import { APP_NAME } from '$lib/brand';
  import BackLink from '$lib/components/BackLink.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import NickField from '$lib/components/NickField.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import PiecePicker from '$lib/components/PiecePicker.svelte';
  import Segmented from '$lib/components/Segmented.svelte';
  import Sheet from '$lib/components/Sheet.svelte';
  import { errorMessage, loc, t } from '$lib/i18n/index.svelte';
  import { ptas } from '$lib/money';
  import { normalizeNick } from '$lib/nick';
  import { session, setMe, type Me } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';

  /** sections that moved to Settings: old links (emails, help, bookmarks) still land in the right place */
  const MOVED = ['appearance', 'play', 'away', 'quiet', 'notifications', 'invite', 'security', 'data', 'language'];
  $effect(() => {
    // also when only the #… changes while already here
    const hash = page.url.hash;
    if (MOVED.includes(hash.replace(/^#p-/, ''))) goto(`${base}/settings${hash}`, { replaceState: true });
  });

  // signing out empties the session a moment before this page goes away
  let last = session.me!;
  const me = $derived((last = session.me ?? last));
  type Form = { display_name: string; piece: string; avatar_color: string; username: string; pronouns: string; address: 'f' | 'm' | 'n' };
  const FIELDS = ['display_name', 'piece', 'avatar_color', 'username', 'pronouns', 'address'] as const;
  const from = (m: Me): Form => ({
    display_name: m.display_name, piece: m.piece, avatar_color: m.avatar_color,
    username: m.username ?? m.username_suggestion ?? '', pronouns: m.pronouns ?? '', address: m.address ?? 'n'
  });
  let form = $state<Form>(from(session.me!));
  const nick = $derived(normalizeNick(form.username));
  /** what is not on the account yet (a @nick only suggested counts: it is not yours until you save it) */
  const changed = $derived(FIELDS.filter((k) => (k === 'username' ? !!nick && nick !== me.username : form[k] !== (me[k] ?? ''))));

  const PHONE_QUERY = '(max-width: 899px)';
  let phone = $state(typeof matchMedia === 'function' && matchMedia(PHONE_QUERY).matches);
  type Row = 'piece' | 'name' | 'nick' | 'address' | 'pronouns' | 'stats';
  let open = $state<Row | null>(null);
  const OF_ROW: Record<Row, (typeof FIELDS)[number][]> = {
    piece: ['piece', 'avatar_color'], name: ['display_name'], nick: ['username'], address: ['address'], pronouns: ['pronouns'], stats: []
  };
  const TITLE: Record<Row, string> = {
    piece: 'profile.piece_color', name: 'profile.row_name', nick: 'profile.row_nick', address: 'profile.address', pronouns: 'profile.row_pronouns', stats: 'stats.title'
  };

  type Stats = { games: { played: number; active: number; finished: number; won: number }; rent: { total: number; week: number };
    best_square: { name: Record<string, string>; amount: number } | null; on_time_streak: number };
  let stats = $state<Stats | null>(null);
  onMount(() => {
    api<Stats>('/me/stats').then((s) => (stats = s)).catch(() => {});
    const mq = matchMedia(PHONE_QUERY);
    const onMedia = () => { phone = mq.matches; close(); };
    mq.addEventListener('change', onMedia);
    return () => mq.removeEventListener('change', onMedia);
  });

  let error = $state<string | null>(null);
  let busy = $state(false);
  function show(row: Row) { form = from(me); error = null; open = row; }
  /** closing a sheet without saving leaves things as they were */
  function close() { if (open) form = from(me); error = null; open = null; }
  function discard() { form = from(me); error = null; }

  async function save(e?: SubmitEvent) {
    e?.preventDefault();
    const row = open;
    // from a sheet, only what that sheet changes
    const what = row ? OF_ROW[row] : changed;
    error = null;
    if (!what.some((k) => changed.includes(k))) { open = null; return; }
    busy = true;
    try {
      const body = Object.fromEntries(what.map((k) => [k, k === 'username' ? nick : form[k]]));
      setMe(await api<Me>('/me', { method: 'PATCH', body }));
      form = from(session.me!);
      open = null;
      toast(t('profile.saved'), 'good');
    } catch (err) {
      error = errorMessage(err instanceof ApiError ? err.code : undefined);
    } finally {
      busy = false;
    }
  }
</script>

<svelte:head><title>{t('profile.title')} · {APP_NAME}</title></svelte:head>

{#snippet identity(who: Form, at: string | null, size: number)}
  <Piece piece={who.piece} color={who.avatar_color} {size} ring />
  <div class="who">
    <p class="name">{who.display_name.trim() || me.display_name}</p>
    <p class="muted">{#if who.pronouns.trim()}{who.pronouns.trim()}{#if at}{' · '}{/if}{/if}{#if at}@{at}{/if}</p>
  </div>
{/snippet}

{#snippet addressPicker()}
  <Segmented label={t('profile.address')} name="address" hideLabel={phone} value={form.address} onchange={(v) => (form.address = v)}
    options={(['f', 'm', 'n'] as const).map((a) => ({ value: a, label: t(`profile.address_short.${a}`) }))} />
  <p class="small muted">{t(`profile.address_ex.${form.address}`)} {t('profile.address_help')}</p>
{/snippet}

{#snippet pronounsField()}
  <label>{t('profile.pronouns')}<input maxlength="20" aria-describedby="pronouns-help" bind:value={form.pronouns} /></label>
  <p class="small muted" id="pronouns-help">{t('profile.pronouns_help')}</p>
{/snippet}

<div class="container stack profile">
  <BackLink />
  <h1>{t('profile.title')}</h1>

  {#if phone}
    <section class="card me" aria-label={t('profile.seen_title')}>
      <div class="id">{@render identity(from(me), me.username, 72)}</div>
      {#if stats?.games.played}
        <ul class="figures">
          <li><span class="big num">{stats.games.played}</span> {t('stats.fig.played', { n: stats.games.played })}</li>
          <li><span class="big num">{stats.games.won}</span> {t('stats.fig.won', { n: stats.games.won })}</li>
          <li><span class="big num">{stats.on_time_streak}</span> {t('stats.fig.streak')}</li>
        </ul>
      {/if}
    </section>

    <ul class="card rows">
      {#each [
        ['piece', t(`piece.${me.piece}`)], ['name', me.display_name], ['nick', me.username ? `@${me.username}` : t('profile.unset')],
        ['address', t(`profile.address_short.${me.address ?? 'n'}`)], ['pronouns', me.pronouns || t('profile.unset')]
      ] as const as [row, value] (row)}
        <li><button type="button" class="plain row" aria-haspopup="dialog" onclick={() => show(row)}>
          <span class="label">{t(row === 'address' ? 'profile.row_address' : TITLE[row])}</span>
          <span class="value">{value}{#if row === 'piece'}<Piece piece={me.piece} color={me.avatar_color} size={28} ring />{/if}</span>
          <Icon name="next" />
        </button></li>
      {/each}
    </ul>
    {#if stats}
      <div class="card rows">
        <button type="button" class="plain row" aria-haspopup="dialog" onclick={() => show('stats')}>
          <span class="label two"><span>{t('stats.title')}</span><span class="small muted">{stats.best_square ? t('stats.star', { name: loc(stats.best_square.name) }) : stats.games.played ? t('stats.rent', stats.rent) : t('stats.first')}</span></span>
          <Icon name="next" />
        </button>
      </div>
    {/if}
  {:else}
    <div class="cols">
      <section class="card mine" aria-label={t('profile.seen_title')}>
        {@render identity(form, nick, 96)}
        {#if stats}
          {#if stats.games.played}
            <ul class="tiles">
              <li><span class="big num">{stats.games.played}</span> {t('stats.tile.played', { n: stats.games.played })}</li>
              <li><span class="big num">{stats.games.won}</span> {t('stats.tile.won')}</li>
              <li><span class="big num">{ptas(stats.rent.total)}</span> {t('stats.tile.rent_total')}</li>
              <li><span class="big num">{stats.on_time_streak}</span> {t('stats.tile.streak', { n: stats.on_time_streak })}</li>
              {#if stats.best_square}<li class="wide"><span class="big">{loc(stats.best_square.name)}</span> {t('stats.tile.best', { amount: stats.best_square.amount })}</li>{/if}
            </ul>
          {:else}
            <p>{t('stats.none')}</p>
          {/if}
        {/if}
      </section>

      <form class="edit" onsubmit={save}>
        <section class="card stack">
          <h2>{t('profile.your_piece')}</h2>
          <PiecePicker bind:piece={form.piece} bind:color={form.avatar_color} />
        </section>
        <section class="card stack" id="p-basics">
          <h2>{t('profile.your_name')}</h2>
          <div class="pair">
            <label>{t('auth.display_name')}<input maxlength="40" required bind:value={form.display_name} /></label>
            <NickField bind:value={form.username} current={me.username} help={t('profile.username_help')} id="profile-nick" />
          </div>
          {@render addressPicker()}
          {@render pronounsField()}
        </section>
        <!-- one bar for everything, only while there is something to save -->
        {#if changed.length || error}
          <div class="card savebar">
            <ErrorBox message={error} />
            <strong role="status">{t('profile.unsaved')}</strong>
            <button type="button" class="secondary" onclick={discard}>{t('profile.discard')}</button>
            <button type="submit" disabled={busy}>{t('common.save')}</button>
          </div>
        {/if}
      </form>
    </div>
  {/if}
</div>

{#if phone && open}
  <Sheet label={t(TITLE[open])} onclose={close}>
    <div class="head">
      <h2>{t(TITLE[open])}</h2>
      <button type="button" class="plain x" aria-label={t('common.close')} onclick={close}><Icon name="close" size="1.3em" /></button>
    </div>
    {#if open === 'stats'}
      {#if stats?.games.played}
        <ul class="facts">
          <li>{t('stats.games', stats.games)}</li>
          {#if stats.games.finished}<li>{t('stats.wins', stats.games)}</li>{/if}
          <li>{t('stats.rent', stats.rent)}</li>
          {#if stats.best_square}<li>{t('stats.best', { name: loc(stats.best_square.name), amount: stats.best_square.amount })}</li>{/if}
          {#if stats.on_time_streak}<li>{t('stats.streak', { n: stats.on_time_streak })}</li>{/if}
        </ul>
      {:else}
        <p>{t('stats.none')}</p>
      {/if}
    {:else}
      <form class="stack" onsubmit={save}>
        {#if open === 'piece'}
          <PiecePicker bind:piece={form.piece} bind:color={form.avatar_color} />
        {:else if open === 'name'}
          <!-- svelte-ignore a11y_autofocus -->
          <label>{t('auth.display_name')}<input maxlength="40" required autofocus aria-describedby="name-help" bind:value={form.display_name} /></label>
          <p class="small muted" id="name-help">{t('profile.name_help')}</p>
        {:else if open === 'nick'}
          <NickField bind:value={form.username} current={me.username} help={t('profile.username_help')} id="profile-nick" />
        {:else if open === 'address'}
          {@render addressPicker()}
        {:else}
          {@render pronounsField()}
        {/if}
        <ErrorBox message={error} />
        <div class="foot"><button type="submit" class="big-save" disabled={busy}>{t('common.save')}</button></div>
      </form>
    {/if}
  </Sheet>
{/if}

<style>
  .profile { max-width: 720px; }
  .profile p, form p { margin-bottom: 0; }
  .who p { margin: 0; }
  .name { font-family: var(--f-display); font-size: 1.5rem; line-height: 1.15; overflow-wrap: anywhere; }
  .who { min-width: 0; }
  ul { list-style: none; margin-bottom: 0; }
  :is(.figures, .tiles, .facts) { margin: 0; padding: 0; }
  .big { display: block; font-family: var(--f-display); font-size: 1.4rem; line-height: 1.2; color: var(--text); }

  /* a phone: who you are, and a row for each thing */
  .me { display: grid; gap: 14px; }
  .id { display: flex; align-items: center; gap: 16px; }
  .figures { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); border-top: 1px solid var(--line); }
  .me .figures { padding-top: 12px; }
  .figures li { text-align: center; font-size: 0.9rem; color: var(--muted); padding: 0 4px; }
  .figures li + li { border-left: 1px solid var(--line); }
  .rows { padding: 4px 16px; }
  .rows li + li { border-top: 1px solid var(--line); }
  .row { display: flex; align-items: center; gap: 10px; width: 100%; min-height: 52px; padding: 6px 0; text-align: left; color: var(--text); }
  .label { font-weight: 700; flex: none; }
  .label.two { display: grid; gap: 2px; flex: 1; min-width: 0; }
  .label.two .small { font-weight: 400; }
  .value { flex: 1; min-width: 0; display: flex; align-items: center; justify-content: flex-end; gap: 8px; text-align: right; color: var(--muted); font-weight: 400; overflow-wrap: anywhere; }
  .row > :global(svg) { flex: none; }

  form.stack { min-width: 0; }
  .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .head h2 { margin: 0; }
  .x { flex: none; width: 44px; height: 44px; margin: -8px -8px -8px 0; }
  /* saving is always at hand, however long the sheet */
  .foot { position: sticky; bottom: calc(-16px - env(safe-area-inset-bottom)); margin-inline: -4px; padding: 10px 4px calc(12px + env(safe-area-inset-bottom)); background: var(--surface-2); }
  .big-save { width: 100%; min-height: 52px; font-size: 1.05rem; }
  .facts { display: grid; gap: 10px; font-size: 1.05rem; line-height: 1.4; }

  /* a computer: how you look on the left, held in sight, and everything you can change on the right */
  @media (min-width: 900px) {
    .profile { max-width: 1080px; }
    .cols { display: grid; grid-template-columns: 300px minmax(0, 1fr); gap: 20px; align-items: start; }
    .mine { position: sticky; top: calc(var(--top-chrome, 64px) + 12px); display: grid; justify-items: center; gap: 14px; text-align: center; }
    .tiles { width: 100%; display: grid; grid-template-columns: 1fr 1fr; gap: 8px; text-align: left; }
    .tiles li { padding: 8px 10px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface-2); font-size: 0.9rem; line-height: 1.3; overflow-wrap: anywhere; }
    .tiles .wide { grid-column: 1 / -1; }
    .edit { display: grid; gap: 16px; min-width: 0; }
    .pair { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: start; }
    .savebar { position: sticky; bottom: 12px; z-index: 4; display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 10px 16px; }
    .savebar strong { flex: 1; }
    .savebar > :global(.error) { flex: 1 0 100%; }
  }
</style>
