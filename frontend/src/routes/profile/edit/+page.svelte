<script lang="ts">
  /*
   * Changing your profile (#111, v3): who you are, your phrase and your cover. What it looks like is
   * /profile; how the app works for you (appearance, notices, security, your data…) is /settings.
   * A phone fits it in one screen: each thing in its row, which opens its own sheet. A computer has
   * room for the whole of it, with how you look on the left, live, and one bar to save.
   */
  import { onMount } from 'svelte';
  import { base } from '$app/paths';
  import type { Page } from '$lib/achievements';
  import { api, ApiError } from '$lib/api';
  import { APP_NAME } from '$lib/brand';
  import BackLink from '$lib/components/BackLink.svelte';
  import CheckRow from '$lib/components/CheckRow.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import NickField from '$lib/components/NickField.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import PieceFrame from '$lib/components/PieceFrame.svelte';
  import ProfileCover from '$lib/components/ProfileCover.svelte';
  import ProfileHead from '$lib/components/ProfileHead.svelte';
  import PiecePicker from '$lib/components/PiecePicker.svelte';
  import Segmented from '$lib/components/Segmented.svelte';
  import Sheet from '$lib/components/Sheet.svelte';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import { normalizeNick } from '$lib/nick';
  import { COVERS, PRIZE_COVERS, type Cover } from '$lib/profile';
  import { session, setMe, type Me } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';

  // signing out empties the session a moment before this page goes away
  let last = session.me!;
  const me = $derived((last = session.me ?? last));
  type Form = { display_name: string; piece: string; avatar_color: string; username: string; pronouns: string; address: 'f' | 'm' | 'n'; motto: string; cover: Cover; frame: string; title: string; house_shown: boolean };
  const FIELDS = ['display_name', 'piece', 'avatar_color', 'username', 'pronouns', 'address', 'motto', 'cover', 'frame', 'title', 'house_shown'] as const;
  const from = (m: Me): Form => ({
    display_name: m.display_name, piece: m.piece, avatar_color: m.avatar_color,
    username: m.username ?? m.username_suggestion ?? '', pronouns: m.pronouns ?? '', address: m.address ?? 'n', motto: m.motto ?? '', cover: m.cover,
    frame: m.frame ?? '', title: m.title ?? '', house_shown: m.house_shown
  });
  let form = $state<Form>(from(session.me!));
  const nick = $derived(normalizeNick(form.username));
  /** what is not on the account yet (a @nick only suggested counts: it is not yours until you save it) */
  const changed = $derived(FIELDS.filter((k) => (k === 'username' ? !!nick && nick !== me.username : form[k] !== (me[k] ?? ''))));

  /** the prizes claimed: they are chosen here, next to what everybody has */
  let won = $state<Page['wear'] | null>(null);
  const covers = $derived([...COVERS, ...((won?.covers ?? (COVERS.includes(me.cover as never) ? [] : [me.cover])) as Cover[])]);
  const frames = $derived(won?.frames ?? (me.frame ? [me.frame] : []));
  const titles = $derived(won?.titles ?? (me.title ? [me.title] : []));

  const PHONE_QUERY = '(max-width: 899px)';
  let phone = $state(typeof matchMedia === 'function' && matchMedia(PHONE_QUERY).matches);
  type Row = 'piece' | 'name' | 'nick' | 'address' | 'pronouns' | 'motto' | 'cover' | 'frame' | 'title' | 'house';
  let open = $state<Row | null>(null);
  const OF_ROW: Record<Row, (typeof FIELDS)[number][]> = {
    piece: ['piece', 'avatar_color'], name: ['display_name'], nick: ['username'], address: ['address'], pronouns: ['pronouns'], motto: ['motto'], cover: ['cover'], frame: ['frame'], title: ['title'], house: ['house_shown']
  };
  const TITLE: Record<Row, string> = {
    piece: 'profile.piece_color', name: 'profile.row_name', nick: 'profile.row_nick', address: 'profile.address', pronouns: 'profile.row_pronouns', motto: 'profile.row_motto', cover: 'profile.row_cover', frame: 'profile.row_frame', title: 'profile.row_title', house: 'profile.house'
  };

  onMount(() => {
    api<Page>('/me/achievements').then((p) => (won = p.wear)).catch(() => {}); // without them, what everybody has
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

<svelte:head><title>{t('profile.edit')} · {APP_NAME}</title></svelte:head>

{#snippet addressPicker()}
  <Segmented label={t('profile.address')} name="address" hideLabel={phone} value={form.address} onchange={(v) => (form.address = v)}
    options={(['f', 'm', 'n'] as const).map((a) => ({ value: a, label: t(`profile.address_short.${a}`) }))} />
  <p class="small muted">{t(`profile.address_ex.${form.address}`)} {t('profile.address_help')}</p>
{/snippet}

{#snippet pronounsField()}
  <label>{t('profile.pronouns')}<input maxlength="20" aria-describedby="pronouns-help" bind:value={form.pronouns} /></label>
  <p class="small muted" id="pronouns-help">{t('profile.pronouns_help')}</p>
{/snippet}

{#snippet mottoField()}
  <label>{t('profile.motto')}<input maxlength="80" aria-describedby="motto-help" placeholder={t('profile.motto_example')} bind:value={form.motto} /></label>
  <p class="small muted" id="motto-help">{t('profile.motto_help')}</p>
{/snippet}

{#snippet coverPicker()}
  <div class="covers" role="radiogroup" aria-label={t('profile.row_cover')}>
    {#each covers as c (c)}
      <label class="choice cover-opt" class:on={form.cover === c}>
        <input type="radio" name="cover" value={c} bind:group={form.cover} />
        <span class="thumb"><ProfileCover cover={c} color={form.avatar_color} height={64} strip={false} /></span>
        <span>{t(`cover.${c}`)}</span>
      </label>
    {/each}
  </div>
  {#if covers.length < COVERS.length + PRIZE_COVERS.length}<p class="small muted">{t('profile.cover_more')} <a href="{base}/achievements">{t('ach.see_mine')}</a></p>{/if}
{/snippet}

{#snippet houseCheck()}
  <CheckRow label={t('profile.house_show')} help={t('profile.house_help')} checked={form.house_shown} onchange={(on) => (form.house_shown = on)} />
{/snippet}

{#snippet framePicker()}
  {#if frames.length}
    <div class="prizes" role="radiogroup" aria-label={t('profile.row_frame')}>
      {#each ['', ...frames] as f (f)}
        <label class="choice prize" class:on={form.frame === f}>
          <input type="radio" name="frame" value={f} bind:group={form.frame} />
          <PieceFrame frame={f || null} piece={form.piece} color={form.avatar_color} size={f ? 76 : 56} />
          <span>{t(`frame.${f || 'none'}`)}</span>
        </label>
      {/each}
    </div>
  {:else}<p class="muted">{t('profile.no_frames')} <a href="{base}/achievements">{t('ach.see_mine')}</a></p>{/if}
{/snippet}

{#snippet titlePicker()}
  {#if titles.length}
    <div class="prizes" role="radiogroup" aria-label={t('profile.row_title')}>
      {#each ['', ...titles] as x (x)}
        <label class="choice prize" class:on={form.title === x}>
          <input type="radio" name="title" value={x} bind:group={form.title} />
          <span class:worn={x}>{t(`title.${x || 'none'}`, { g: form.address })}</span>
        </label>
      {/each}
    </div>
  {:else}<p class="muted">{t('profile.no_titles')} <a href="{base}/achievements">{t('ach.see_mine')}</a></p>{/if}
{/snippet}

<div class="container stack profile">
  <BackLink />
  <h1>{t('profile.edit')}</h1>

  {#if phone}
    <ul class="card rows">
      {#each [
        ['piece', t(`piece.${me.piece}`)], ['name', me.display_name], ['nick', me.username ? `@${me.username}` : t('profile.unset')],
        ['address', t(`profile.address_short.${me.address ?? 'n'}`)], ['pronouns', me.pronouns || t('profile.unset')],
        ['motto', me.motto || t('profile.unset')], ['cover', t(`cover.${me.cover}`)],
        ['frame', t(`frame.${me.frame ?? 'none'}`)], ['title', t(`title.${me.title ?? 'none'}`, { g: me.address })],
        ...(me.house ? [['house', t(me.house_shown ? 'profile.house_seen' : 'profile.house_unseen')] as const] : [])
      ] as const as [row, value] (row)}
        <li><button type="button" class="plain row" aria-haspopup="dialog" onclick={() => show(row)}>
          <span class="label">{t(row === 'address' ? 'profile.row_address' : TITLE[row])}</span>
          <span class="value">{value}{#if row === 'piece'}<Piece piece={me.piece} color={me.avatar_color} size={28} ring />{/if}</span>
          <Icon name="next" />
        </button></li>
      {/each}
    </ul>
  {:else}
    <div class="cols">
      <section class="card mine" aria-label={t('profile.seen_title')}>
        <ProfileHead small title={false} who={{ name: form.display_name.trim() || me.display_name, piece: form.piece, color: form.avatar_color,
          username: nick || null, pronouns: form.pronouns.trim() || null, motto: form.motto.trim() || null, cover: form.cover,
          frame: form.frame || null, title: form.title || null, house: me.house && form.house_shown, address: form.address }} />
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
        <section class="card stack">
          <h2>{t('profile.look')}</h2>
          {@render mottoField()}
          <h3>{t('profile.row_cover')}</h3>
          {@render coverPicker()}
          <h3>{t('profile.row_frame')}</h3>
          {@render framePicker()}
          <h3>{t('profile.row_title')}</h3>
          {@render titlePicker()}
          {#if me.house}
            <h3>{t('profile.house')}</h3>
            {@render houseCheck()}
          {/if}
        </section>
        <!-- one bar for everything, only while there is something to save -->
        {#if changed.length || error}
          <div class="card savebar" data-dock>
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
        {:else if open === 'pronouns'}
          {@render pronounsField()}
        {:else if open === 'motto'}
          {@render mottoField()}
        {:else if open === 'frame'}
          {@render framePicker()}
        {:else if open === 'title'}
          {@render titlePicker()}
        {:else if open === 'house'}
          {@render houseCheck()}
        {:else}
          {@render coverPicker()}
        {/if}
        <ErrorBox message={error} />
        <div class="foot" data-dock><button type="submit" class="big-save" disabled={busy}>{t('common.save')}</button></div>
      </form>
  </Sheet>
{/if}

<style>
  .profile { max-width: 720px; }
  .profile p, form p { margin-bottom: 0; }
  ul { list-style: none; margin-bottom: 0; }
  form h3 { margin: 10px 0 0; font-size: 1rem; }
  .covers { display: grid; grid-template-columns: 1fr 1fr; gap: 14px 12px; }
  .cover-opt { display: grid; gap: 6px; padding: 8px; cursor: pointer; min-width: 0; }
  .prizes { display: grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); gap: 14px 12px; }
  .prize { display: grid; justify-items: center; align-content: center; gap: 8px; padding: 10px 8px; cursor: pointer; text-align: center; }
  .worn { color: var(--accent); font-style: italic; font-weight: 700; }
  .thumb { display: block; overflow: hidden; border-radius: var(--radius-sm); }

  /* a phone: a row for each thing */
  .rows { padding: 4px 16px; }
  .rows li + li { border-top: 1px solid var(--line); }
  .row { display: flex; align-items: center; gap: 10px; width: 100%; min-height: 52px; padding: 6px 0; text-align: left; color: var(--text); }
  .label { font-weight: 700; flex: none; }
  .value { flex: 1; min-width: 0; display: flex; align-items: center; justify-content: flex-end; gap: 8px; text-align: right; color: var(--muted); font-weight: 400; overflow-wrap: anywhere; }
  .row > :global(svg) { flex: none; }

  form.stack { min-width: 0; }
  .head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .head h2 { margin: 0; }
  .x { flex: none; width: 44px; height: 44px; margin: -8px -8px -8px 0; }
  /* saving is always at hand, however long the sheet */
  .foot { position: sticky; bottom: calc(-16px - env(safe-area-inset-bottom)); margin-inline: -4px; padding: 10px 4px calc(12px + env(safe-area-inset-bottom)); background: var(--surface-2); }
  .big-save { width: 100%; min-height: 52px; font-size: 1.05rem; }

  /* a computer: how you look on the left, held in sight, and everything you can change on the right */
  @media (min-width: 900px) {
    .profile { max-width: 1080px; }
    .cols { display: grid; grid-template-columns: 300px minmax(0, 1fr); gap: 20px; align-items: start; }
    .mine { position: sticky; top: calc(var(--top-chrome, 64px) + 12px); padding: 0; overflow: hidden; }
    .edit { display: grid; gap: 16px; min-width: 0; }
    .pair { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: start; }
    .savebar { position: sticky; bottom: 12px; z-index: 4; display: flex; flex-wrap: wrap; align-items: center; gap: 10px; padding: 10px 16px; }
    .savebar strong { flex: 1; }
    .savebar > :global(.error) { flex: 1 0 100%; }
  }
</style>
