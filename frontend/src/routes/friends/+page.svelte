<script lang="ts">
  /*
   * Amigos (#26, proposal B): your friends, the requests and adding someone by @nick or friend
   * code. On a phone three tabs (Amistades / Solicitudes with the number waiting / Añadir), each a
   * short screen; on a wide screen everything in two columns. Nobody is ever searched by e-mail,
   * and looking someone up shows one person, never a list.
   */
  import { onMount } from 'svelte';
  import { replaceState } from '$app/navigation';
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { api, ApiError } from '$lib/api';
  import CopyLink from '$lib/components/CopyLink.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import ReportSheet from '$lib/components/ReportSheet.svelte';
  import Sheet from '$lib/components/Sheet.svelte';
  import { askConfirm } from '$lib/confirm.svelte';
  import { codeLink, parseWho, type Overview, type Person, type Relation } from '$lib/friends.svelte';
  import { APP_NAME } from '$lib/brand';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import { session } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';
  import { turns } from '$lib/turns.svelte';
  import PersonRow from './PersonRow.svelte';

  type Tab = 'amistades' | 'solicitudes' | 'anadir';
  const TABS: [Tab, string][] = [['amistades', 'friends.tab.friends'], ['solicitudes', 'friends.tab.requests'], ['anadir', 'friends.tab.add']];
  const PHONE_QUERY = '(max-width: 899px)';

  let data = $state<Overview | null>(null);
  let error = $state<string | null>(null);
  let phone = $state(typeof matchMedia === 'function' && matchMedia(PHONE_QUERY).matches);
  const fromHash = (hash = page.url.hash): Tab | null => {
    const id = hash.slice(1);
    return TABS.some(([tab]) => tab === id) ? (id as Tab) : null;
  };
  let current = $state<Tab>(fromHash() ?? 'amistades');
  const waiting = $derived(data?.received.length ?? 0);
  const link = $derived(data ? codeLink(page.url.origin, data.code) : '');
  const prettyCode = $derived(data ? `${data.code.slice(0, 4)} ${data.code.slice(4)}` : '');

  async function run(fn: () => Promise<void>) {
    error = null;
    try { await fn(); } catch (err) { error = errorMessage(err instanceof ApiError ? err.code : undefined); }
  }
  async function load() {
    data = await api<Overview>('/friends');
    // the number next to «Amigos» follows what is on screen
    if (session.me) session.me.friend_requests = data.received.length;
  }

  onMount(() => {
    const mq = matchMedia(PHONE_QUERY);
    const onMedia = () => (phone = mq.matches);
    // `location`, not `page.url`: the router has not caught up yet when the event fires
    const onHash = () => { const id = fromHash(location.hash); if (id) current = id; };
    mq.addEventListener('change', onMedia);
    addEventListener('hashchange', onHash);
    run(load);
    // a link with someone's code (`?code=`): straight to Añadir, with that person looked up
    const code = page.url.searchParams.get('code');
    if (code) {
      who = code;
      choose('anadir');
      findNow();
    }
    return () => { mq.removeEventListener('change', onMedia); removeEventListener('hashchange', onHash); clearTimeout(timer); };
  });

  // ------------------------------------------------------------------ tabs (phone)
  function choose(id: Tab, focus = false) {
    current = id;
    replaceState(`${page.url.pathname}#${id}`, {});
    if (phone) scrollTo({ top: 0 });
    if (focus) document.getElementById(`t-${id}`)?.focus({ preventScroll: true });
  }
  function tabKeys(e: KeyboardEvent) {
    const i = TABS.findIndex(([id]) => id === current);
    const n = TABS.length;
    const to = { ArrowRight: i + 1, ArrowLeft: i - 1 + n, Home: 0, End: n - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault();
    choose(TABS[to % n][0], true);
  }

  // ------------------------------------------------------------------ the «…» menu of a row
  let menu = $state<string | null>(null);
  function toggle(key: string) { menu = menu === key ? null : key; }
  function keys(e: KeyboardEvent) {
    if (e.key === 'Escape' && menu) {
      const button = document.getElementById(`more-${menu}`);
      menu = null;
      button?.focus();
    }
  }
  function outside(e: PointerEvent) {
    if (menu && !(e.target as Element).closest?.('.more-wrap')) menu = null;
  }

  // ------------------------------------------------------------------ looking someone up
  let who = $state('');
  let found = $state<(Person & { relation: Relation }) | null>(null);
  let foundBy = $state<{ code?: string; nick?: string } | null>(null);
  let notFound = $state<string | null>(null);
  let timer: ReturnType<typeof setTimeout> | undefined;
  function onWho() {
    clearTimeout(timer);
    found = null;
    notFound = null;
    if (parseWho(who)) timer = setTimeout(findNow, 450);
  }
  async function findNow() {
    const q = parseWho(who);
    if (!q) return;
    const one = (params: Record<string, string>) => api<Person & { relation: Relation }>(`/friends/lookup?${new URLSearchParams(params)}`);
    try {
      if (q.code) {
        try {
          found = await one({ code: q.code });
          foundBy = { code: q.code };
          return;
        } catch (err) {
          if (!(err instanceof ApiError && err.code === 'person_not_found' && q.nick)) throw err;
        }
      }
      found = await one({ nick: q.nick! });
      foundBy = { nick: q.nick };
    } catch (err) {
      const code = err instanceof ApiError ? err.code : undefined;
      notFound = code === 'person_not_found' ? t('friends.not_found') : errorMessage(code);
    }
  }
  const sendFound = () => run(async () => {
    if (!found || !foundBy) return;
    const r = await api<{ relation: Relation }>('/friends/requests', { method: 'POST', body: foundBy });
    toast(t(r.relation === 'friend' ? 'friends.accepted_ok' : 'friends.sent_ok', { name: found.name }), 'good');
    found = { ...found, relation: r.relation };
    await load();
  });

  // ------------------------------------------------------------------ actions
  const addSuggested = (p: Person) => run(async () => {
    const r = await api<{ relation: Relation }>(`/friends/requests?user_id=${p.id}`, { method: 'POST' });
    toast(t(r.relation === 'friend' ? 'friends.accepted_ok' : 'friends.sent_ok', { name: p.name }), 'good');
    await load();
  });
  const accept = (p: Person & { friendship_id: number }) => run(async () => {
    await api(`/friends/requests/${p.friendship_id}/accept`, { method: 'POST' });
    toast(t('friends.accepted_ok', { name: p.name }), 'good');
    await load();
  });
  const drop = (friendshipId: number) => run(async () => {
    await api(`/friends/${friendshipId}`, { method: 'DELETE' });
    await load();
  });
  async function unfriend(p: Person & { friendship_id: number }) {
    menu = null;
    if (await askConfirm({ title: t('friends.remove_title', { name: p.name }), body: t('friends.remove_body'), confirm: t('friends.menu.remove'), danger: true })) {
      await drop(p.friendship_id);
      toast(t('friends.done'));
    }
  }
  async function block(p: Person) {
    menu = null;
    if (!(await askConfirm({ title: t('friends.block_title', { name: p.name }), body: t('friends.block_body'), confirm: t('friends.menu.block'), danger: true }))) return;
    await run(async () => {
      await api(`/friends/blocks?user_id=${p.id}`, { method: 'POST' });
      toast(t('friends.done'));
      await load();
    });
  }
  // reporting someone (#130): from the same «…» menu as blocking, with «block them too» in the sheet
  let reporting = $state<Person | null>(null);
  function openReport(p: Person) {
    // the sheet gives the focus back to the «…» button when it closes (the menu item goes away)
    const button = menu ? document.getElementById(`more-${menu}`) : null;
    menu = null;
    button?.focus();
    reporting = p;
  }
  const unblock = (blockId: number) => run(async () => {
    await api(`/friends/blocks/${blockId}`, { method: 'DELETE' });
    await load();
  });
  async function newCode() {
    if (!(await askConfirm({ title: t('friends.new_code_title'), body: t('friends.new_code_body'), confirm: t('friends.new_code') }))) return;
    await run(async () => {
      const r = await api<{ code: string }>('/friends/code', { method: 'POST' });
      if (data) data.code = r.code;
      toast(t('friends.code_changed'), 'good');
    });
  }
  async function shareCode() {
    if (navigator.share) {
      try { await navigator.share({ title: APP_NAME, url: link }); return; } catch { /* closed: show the code instead */ }
    }
    if (phone) choose('anadir');
    document.getElementById('code-card')?.scrollIntoView({ block: 'center' });
  }

  // ------------------------------------------------------------------ inviting a friend to one of your rooms
  let inviting = $state<Person | null>(null);
  const rooms = $derived(turns.games.filter((g) => g.status === 'lobby'));
  function openInvite(p: Person) {
    menu = null;
    inviting = p;
  }
  const inviteTo = (gameId: string, gameName: string) => run(async () => {
    const p = inviting;
    if (!p) return;
    const r = await api<{ added: number[] }>(`/friends/invite/${gameId}`, { method: 'POST', body: { user_ids: [p.id] } });
    inviting = null;
    toast(r.added.length ? t('friends.invited_ok', { game: gameName, names: p.name }) : t('friends.invited_none'), r.added.length ? 'good' : 'info', 6000,
      r.added.length ? `${base}/games/${gameId}` : undefined);
  });
</script>

<svelte:window onkeydown={keys} onpointerdown={outside} />
<svelte:head><title>{t('friends.title')} · {APP_NAME}</title></svelte:head>

{#snippet more(key: string, p: Person, items: 'friend' | 'request' | 'played', friendshipId = 0)}
  <span class="more-wrap">
    <button type="button" class="small secondary icon-only" id="more-{key}" aria-expanded={menu === key} aria-controls="menu-{key}"
      aria-label={t('friends.more_named', { name: p.name })} onclick={() => toggle(key)}><Icon name="more" /></button>
    <ul class="menu card" id="menu-{key}" hidden={menu !== key}>
      {#if items === 'friend'}
        <li><button type="button" class="plain" onclick={() => openInvite(p)}><Icon name="people" /> {t('friends.menu.invite')}</button></li>
        <li><button type="button" class="plain" onclick={() => unfriend({ ...p, friendship_id: friendshipId })}><Icon name="back" /> {t('friends.menu.remove')}</button></li>
      {/if}
      <li><button type="button" class="plain danger-text" onclick={() => block(p)}><Icon name="shield" /> {t('friends.menu.block')}</button></li>
      <li><button type="button" class="plain" onclick={() => openReport(p)}><Icon name="flag" /> {t('friends.menu.report')}</button></li>
    </ul>
  </span>
{/snippet}

{#snippet requestsCard()}
  <section class="card" aria-labelledby="h-requests">
    <h2 id="h-requests">{t('friends.tab.requests')}{#if waiting}<span class="count" aria-hidden="true">{waiting}</span><span class="vh">, {t('friends.unanswered', { n: waiting })}</span>{/if}</h2>
    {#if data && !data.received.length && !data.sent.length}
      <div class="empty">
        <p><strong>{t('friends.no_requests')}</strong></p>
        <p class="muted">{t('friends.no_requests_body')}</p>
      </div>
    {/if}
    {#if data?.received.length}
      <h3>{t('friends.received')}</h3>
      <ul class="people">
        {#each data.received as r (r.friendship_id)}
          <PersonRow person={r}>
            <button type="button" class="small" onclick={() => accept(r)} aria-label={t('friends.accept_named', { name: r.name })}><Icon name="check" /> {t('friends.accept')}</button>
            <button type="button" class="small secondary" onclick={() => drop(r.friendship_id)} aria-label={t('friends.reject_named', { name: r.name })}>{t('friends.reject')}</button>
            {@render more(`r${r.friendship_id}`, r, 'request', r.friendship_id)}
          </PersonRow>
        {/each}
      </ul>
    {/if}
    {#if data?.sent.length}
      <h3>{t('friends.sent')}</h3>
      <ul class="people">
        {#each data.sent as s (s.friendship_id)}
          <PersonRow person={s}>
            <span class="muted small">{t('friends.waiting')}</span>
            <button type="button" class="small secondary" onclick={() => drop(s.friendship_id)} aria-label={t('friends.cancel_named', { name: s.name })}>{t('common.cancel')}</button>
          </PersonRow>
        {/each}
      </ul>
    {/if}
  </section>
{/snippet}

{#snippet friendsCard()}
  <section class="card" aria-labelledby="h-friends">
    {#if data && !data.friends.length}
      <div class="empty center">
        <Icon name="people" size="2.2em" />
        <h2 id="h-friends">{t('friends.empty_title')}</h2>
        <p class="muted">{t('friends.empty_body')}</p>
        <button type="button" onclick={shareCode}><Icon name="share" /> {t('friends.share_code')}</button>
      </div>
    {:else}
      <h2 id="h-friends">{t('friends.yours')} <span class="muted small">({data?.friends.length ?? 0})</span></h2>
      <ul class="people">
        {#each data?.friends ?? [] as f (f.friendship_id)}
          <PersonRow person={f}>
            <button type="button" class="small secondary" onclick={() => openInvite(f)} aria-label={t('friends.invite_named', { name: f.name })}>{t('friends.invite')}</button>
            {@render more(`f${f.friendship_id}`, f, 'friend', f.friendship_id)}
          </PersonRow>
        {/each}
      </ul>
    {/if}
  </section>
{/snippet}

{#snippet playedCard()}
  {#if data?.suggestions.length}
    <section class="card" aria-labelledby="h-played">
      <h2 id="h-played">{t('friends.played')}</h2>
      <ul class="people">
        {#each data.suggestions as s (s.id)}
          <PersonRow person={s} note={t('friends.games_together', { n: s.games_together })}>
            <button type="button" class="small secondary" onclick={() => addSuggested(s)} aria-label={t('friends.add_named', { name: s.name })}>+ {t('friends.add')}</button>
            {@render more(`s${s.id}`, s, 'played')}
          </PersonRow>
        {/each}
      </ul>
      <p class="small muted">{t('friends.played_help')}</p>
    </section>
  {/if}
{/snippet}

{#snippet blockedCard()}
  {#if data?.blocked.length}
    <details class="card blocked">
      <summary><h2>{t('friends.blocked')} <span class="muted small">({data.blocked.length})</span></h2></summary>
      <ul class="people">
        {#each data.blocked as b (b.block_id)}
          <PersonRow person={b}>
            <button type="button" class="small secondary" onclick={() => unblock(b.block_id)} aria-label={t('friends.unblock_named', { name: b.name })}>{t('friends.unblock')}</button>
          </PersonRow>
        {/each}
      </ul>
      <p class="small muted">{t('friends.blocked_help')}</p>
    </details>
  {/if}
{/snippet}

{#snippet addCard()}
  <section class="card stack" aria-labelledby="h-add">
    <h2 id="h-add">{t('friends.tab.add')}</h2>
    <label>{t('friends.find_label')}
      <input bind:value={who} oninput={onWho} onkeydown={(e) => e.key === 'Enter' && (clearTimeout(timer), findNow())}
        autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="40" aria-describedby="find-help" />
    </label>
    <div aria-live="polite">
      {#if found}
        <ul class="people found">
          <PersonRow person={found}>
            {#if found.relation === 'none'}
              <button type="button" class="small" onclick={sendFound}>{t('friends.send')}</button>
            {:else}
              <span class="small muted">{t(`friends.rel.${found.relation}`)}</span>
            {/if}
          </PersonRow>
        </ul>
      {:else if notFound}
        <p class="small">{notFound}</p>
      {/if}
    </div>
    <p class="small muted" id="find-help">{t('friends.find_help')}</p>
  </section>
{/snippet}

{#snippet codeCard()}
  <section class="card stack" id="code-card" aria-labelledby="h-code">
    <h2 id="h-code">{t('friends.code_title')}</h2>
    <p class="small muted">{t('friends.code_help')}</p>
    {#if data}
      <p class="code" aria-label={data.code.split('').join(' ')}>{prettyCode}</p>
      <CopyLink value={link} label={t('friends.code_link')} title={APP_NAME} />
      <div class="row"><button type="button" class="secondary" onclick={newCode} aria-describedby="new-code-hint">{t('friends.new_code')}</button>
        <span class="small muted" id="new-code-hint">{t('friends.new_code_hint')}</span></div>
    {/if}
  </section>
{/snippet}

<div class="container stack friends">
  <h1>{t('friends.title')}</h1>
  <ErrorBox message={error} />
  {#if phone}
    <!-- svelte-ignore a11y_interactive_supports_focus -->
    <!-- a row that slides sideways if it has to (the layout check reaches its tabs by sliding it) -->
    <div class="tabs" role="tablist" data-slides aria-label={t('friends.sections')} onkeydown={tabKeys}>
      {#each TABS as [id, label] (id)}
        <button type="button" class="tab" role="tab" id="t-{id}" aria-controls="p-{id}" aria-selected={current === id}
          tabindex={current === id ? 0 : -1} onclick={() => choose(id)}>{t(label)}{#if id === 'solicitudes' && waiting}<span class="count" aria-hidden="true">{waiting}</span><span class="vh">, {t('friends.unanswered', { n: waiting })}</span>{/if}</button>
      {/each}
    </div>
    <div class="panel stack" role="tabpanel" id="p-amistades" aria-labelledby="t-amistades" hidden={current !== 'amistades'}>
      {@render friendsCard()}{@render playedCard()}{@render blockedCard()}
    </div>
    <div class="panel stack" role="tabpanel" id="p-solicitudes" aria-labelledby="t-solicitudes" hidden={current !== 'solicitudes'}>
      {@render requestsCard()}
    </div>
    <div class="panel stack" role="tabpanel" id="p-anadir" aria-labelledby="t-anadir" hidden={current !== 'anadir'}>
      {@render addCard()}{@render codeCard()}
    </div>
  {:else}
    <div class="cols">
      <div class="col stack">{@render requestsCard()}{@render friendsCard()}{@render playedCard()}</div>
      <div class="col stack">{@render codeCard()}{@render addCard()}{@render blockedCard()}</div>
    </div>
  {/if}
</div>

{#if inviting}
  <Sheet label={t('friends.invite_title', { name: inviting.name })} onclose={() => (inviting = null)}>
    <div class="row between">
      <h2>{t('friends.invite_title', { name: inviting.name })}</h2>
      <button type="button" class="small secondary" onclick={() => (inviting = null)}>{t('common.close')}</button>
    </div>
    {#if rooms.length}
      <p>{t('friends.invite_pick')}</p>
      <ul class="rooms">
        {#each rooms as g (g.id)}
          {@const already = g.players.includes(inviting.name)}
          <li><button type="button" class="secondary room" disabled={already} onclick={() => inviteTo(g.id, g.name)}>
            <strong>{g.name}</strong><span class="small muted">{already ? t('friends.in_room') : g.players.join(', ')}</span></button></li>
        {/each}
      </ul>
    {:else}
      <p>{t('friends.invite_none')}</p>
      <a class="btn" href="{base}/games/new">{t('new.title')}</a>
    {/if}
  </Sheet>
{/if}

{#if reporting}
  <ReportSheet target={{ kind: 'user', id: reporting.id, name: reporting.name, block: { userId: reporting.id } }}
    onclose={() => (reporting = null)} ondone={({ blocked }) => blocked && run(load)} />
{/if}

<style>
  .friends { max-width: 1040px; }
  h2 { font-size: 1.15rem; margin: 0 0 6px; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  h3 { font-size: 0.95rem; margin: 12px 0 2px; }
  .people { list-style: none; margin: 0; padding: 0; }
  .cols { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: 16px; align-items: start; }
  .col > * + * { margin-top: 16px; }
  .panel[hidden] { display: none !important; }
  .count {
    display: inline-flex; align-items: center; justify-content: center; min-width: 1.4em; height: 1.4em; padding: 0 5px; margin-left: 6px;
    border-radius: var(--radius-tag); background: var(--accent); color: var(--accent-ink); font-size: 0.75rem; font-weight: 800;
  }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  .empty { padding: 8px 0; }
  .empty.center { display: grid; justify-items: center; text-align: center; gap: 8px; padding: 12px 4px; }
  .empty.center h2 { justify-content: center; }
  .code {
    margin: 0; padding: 12px; text-align: center; font-size: clamp(1.6rem, 7vw, 2.2rem); font-weight: 800; letter-spacing: 0.12em;
    font-family: var(--font-display, inherit); border: 2px dashed var(--line); border-radius: var(--radius-sm); background: var(--surface-2);
  }
  .blocked summary { cursor: pointer; list-style: none; display: flex; align-items: center; gap: 6px; min-height: 44px; }
  .blocked summary::before { content: '▸'; color: var(--muted); }
  .blocked[open] summary::before { content: '▾'; }
  .blocked summary h2 { margin: 0; }
  .blocked summary::-webkit-details-marker { display: none; }
  .more-wrap { position: relative; display: inline-flex; }
  .icon-only { min-width: 44px; justify-content: center; }
  .menu {
    position: absolute; right: 0; top: calc(100% + 4px); z-index: 20; min-width: 220px; list-style: none; margin: 0; padding: 6px;
    display: grid; gap: 2px; box-shadow: var(--shadow, 0 8px 24px rgb(0 0 0 / 0.18));
  }
  .menu[hidden] { display: none; }
  .menu button {
    display: flex; align-items: center; gap: 8px; width: 100%; min-height: 44px; padding: 8px 12px; border-radius: var(--radius-sm);
    color: var(--text); background: transparent; box-shadow: none; font-weight: 700; text-align: left; justify-content: flex-start;
  }
  .menu button:hover { background: var(--surface-2); }
  /* blocking in the danger colour, with its icon and its word; reporting stays quiet, like in the chat */
  .menu .danger-text { color: var(--bad); }
  .between { justify-content: space-between; }
  .rooms { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
  .room { display: grid; gap: 2px; width: 100%; text-align: left; justify-items: start; }
  /* phones: the sections as a row of tabs, held under the header (like Ajustes) */
  .tabs {
    position: sticky; top: var(--top-chrome, 64px); z-index: 5; display: flex; overflow-x: auto; scrollbar-width: none;
    margin-inline: -16px; padding-inline: 8px; background: var(--bg); border-bottom: 2px solid var(--line);
  }
  .tabs::-webkit-scrollbar { display: none; }
  :global(:root[data-skin]) .tabs button.tab.tab {
    flex: 1 0 auto; white-space: nowrap; min-height: 44px; padding: 10px 12px; margin: 0; border: 0; border-radius: 0;
    background: transparent; box-shadow: none; color: var(--muted); font: inherit; font-size: 0.95rem; text-transform: none; letter-spacing: 0;
    display: inline-flex; align-items: center; justify-content: center;
  }
  :global(:root[data-skin]) .tabs button.tab.tab[aria-selected='true'] { color: var(--text); font-weight: 800; box-shadow: inset 0 -3px 0 var(--accent); }
</style>
