<script lang="ts">
  /*
   * «Logros» (v3): what waits to be claimed on top, and the whole list by families: yours, how far
   * you are with the rest and, of the secret ones, only that they are there.
   */
  import { onMount } from 'svelte';
  import { base } from '$app/paths';
  import { isItem, lineOf, nameOf, prizeName, waitingPrizes, type Item, type Page, type Prize } from '$lib/achievements';
  import { api, ApiError } from '$lib/api';
  import { APP_NAME } from '$lib/brand';
  import AchievementSheet from '$lib/components/AchievementSheet.svelte';
  import BackLink from '$lib/components/BackLink.svelte';
  import ErrorBox from '$lib/components/ErrorBox.svelte';
  import Icon from '$lib/components/Icon.svelte';
  import Medal from '$lib/components/Medal.svelte';
  import PrizeView from '$lib/components/PrizeView.svelte';
  import Sheet from '$lib/components/Sheet.svelte';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import { session } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';

  let data = $state<Page | null>(null);
  let error = $state<string | null>(null);
  let open = $state<Item | null>(null);
  let prizes = $state<Prize[] | null>(null); // the ones that came with claiming everything at once
  let busy = $state(false);

  const message = (err: unknown) => errorMessage(err instanceof ApiError ? err.code : undefined);
  function got(page: Page) {
    data = page;
    if (session.me) session.me.to_claim = page.families.flatMap((f) => f.items).filter((i) => isItem(i) && i.claim.length).length;
  }
  onMount(() => { api<Page>('/me/achievements').then(got).catch((err) => (error = message(err))); });

  const waiting = $derived((data?.families ?? []).flatMap((f) => f.items).filter(isItem).filter((i) => i.claim.length));
  const prizeLine = (i: Item) => { const [p] = waitingPrizes(i); const s = t(`prize.kind.${p?.kind ?? 'medal'}`); return s[0].toUpperCase() + s.slice(1); };

  async function claimAll() {
    busy = true;
    try {
      const n = waiting.length;
      const r = await api<{ prizes: Prize[]; page: Page }>('/me/achievements/claim', { method: 'POST', body: {} });
      got(r.page);
      if (r.prizes.length) prizes = r.prizes;
      else toast(t('ach.claimed_all', { n }), 'good');
    } catch (err) {
      toast(message(err), 'error');
    } finally {
      busy = false;
    }
  }
</script>

<svelte:head><title>{t('nav.achievements')} · {APP_NAME}</title></svelte:head>

{#snippet pips(i: Item)}
  {#if i.goals.length > 1}<span class="pips" aria-hidden="true">{#each i.goals as _, n (n)}<i class:on={n < i.level}></i>{/each}</span><span class="vh">{t('ach.level', { n: i.level, of: i.goals.length })}. </span>{/if}
{/snippet}

<div class="container stack page">
  <BackLink />
  <header>
    <h1>{t('nav.achievements')}</h1>
    {#if data}<p class="muted">{t('ach.count', { n: data.got, of: data.total })}</p>{/if}
  </header>
  <ErrorBox message={error} />
  {#if data}
    {#if data.reading}<p class="notice" role="status">{t('ach.reading')}</p>{/if}
    {#if waiting.length}
      <section class="card" aria-labelledby="h-claim">
        <div class="head"><h2 id="h-claim">{t('ach.to_claim')}</h2><span class="muted">{waiting.length}</span></div>
        <ul class="grid tray">
          {#each waiting.slice(0, 6) as i (i.key)}
            <li><button type="button" class="plain one" aria-haspopup="dialog" onclick={() => (open = i)}>
              <Medal name={i.key} state="gold" dot /><strong>{nameOf(i.key)}</strong><span class="small muted">{prizeLine(i)}</span>
            </button></li>
          {/each}
        </ul>
        <button type="button" class="all" disabled={busy} onclick={claimAll}>{waiting.length > 1 ? t('ach.claim_all', { n: waiting.length }) : t('ach.claim')}</button>
      </section>
    {/if}

    {#each data.families as f (f.id)}
      {@const mine = f.items.filter((i) => isItem(i) && i.level).length}
      <section aria-labelledby="h-{f.id}">
        <div class="head line"><h2 id="h-{f.id}">{t(`ach.family.${f.id}`)}</h2><span class="muted">{t('ach.family_count', { n: mine, of: f.items.length })}</span></div>
        <ul class="grid">
          {#each f.items as i, n (n)}
            <li>
              {#if isItem(i)}
                <button type="button" class="plain one" aria-haspopup="dialog" onclick={() => (open = i)}>
                  <Medal name={i.key} state={i.claim.length ? 'gold' : i.level ? 'done' : 'off'} dot={i.claim.length > 0} />
                  <strong>{nameOf(i.key)}</strong>{@render pips(i)}<span class="small" class:muted={!i.claim.length} class:claim={i.claim.length}>{lineOf(i)}</span>
                </button>
              {:else}
                <div class="one"><Medal name={null} state="off" /><strong>{t('ach.secret')}</strong><span class="small muted">{t('ach.secret_help')}</span></div>
              {/if}
            </li>
          {/each}
        </ul>
      </section>
    {/each}
  {/if}
</div>

{#if open}
  <AchievementSheet item={open} onclaimed={got} onclose={() => (open = null)} />
{:else if prizes}
  <Sheet label={t('ach.your_prizes')} onclose={() => (prizes = null)}>
    <div class="head"><h2>{t('ach.your_prizes')}</h2><button type="button" class="plain x" aria-label={t('common.close')} onclick={() => (prizes = null)}><Icon name="close" size="1.3em" /></button></div>
    <p>{t('ach.got_prizes')}</p>
    <ul class="won">
      {#each prizes as p (p.kind + p.id)}<li><PrizeView prize={p} /><span>{t(`prize.named.${p.kind}`, { name: prizeName(p, session.me?.address) })}</span></li>{/each}
    </ul>
    <div class="buttons">
      <a class="btn" href="{base}/profile/edit">{t('ach.choose')}</a>
      <button type="button" class="secondary" onclick={() => (prizes = null)}>{t('ach.not_now')}</button>
    </div>
  </Sheet>
{/if}

<style>
  .page { max-width: 720px; }
  header h1, header p, .head h2, .head ~ p { margin: 0; }
  ul { list-style: none; margin: 0; padding: 0; }
  .head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; }
  section:not(.card) { margin-top: 18px; }
  .line { padding-bottom: 4px; border-bottom: 2px solid var(--text); }
  .grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px 8px; margin-top: 16px; }
  .one { display: grid; justify-items: center; align-content: start; gap: 5px; width: 100%; height: 100%; padding: 4px 0; text-align: center; line-height: 1.2; color: var(--text); font-weight: 400; border-radius: var(--radius-sm); overflow-wrap: break-word; hyphens: auto; }
  .one strong { font-size: 0.98rem; }
  button.one:hover strong { text-decoration: underline; }
  .claim { color: var(--accent); font-weight: 700; }
  .pips { display: flex; gap: 4px; }
  .pips i { width: 18px; height: 7px; border: 1.5px solid var(--text); border-radius: 2px; }
  .pips i.on { background: var(--accent); }
  .all { width: 100%; margin-top: 16px; min-height: 52px; }
  .x { flex: none; width: 44px; height: 44px; margin: -8px -8px -8px 0; }
  .won { display: grid; gap: 14px; }
  .won li { display: grid; gap: 6px; }
  .buttons { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
  @media (min-width: 900px) {
    .page { max-width: 1000px; }
    .grid { grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 22px 14px; }
  }
</style>
