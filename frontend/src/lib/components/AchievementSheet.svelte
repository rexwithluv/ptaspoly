<script lang="ts">
  /*
   * One achievement (v3): claiming it when it is waiting, trying on the prize that came with it, or
   * how far you are. Claiming never expires, so closing it changes nothing.
   */
  import { countText, didOf, howOf, levelsText, nameOf, prizeName, progressOf, waitingPrizes, type Item, type Page, type Prize } from '$lib/achievements';
  import { api, ApiError } from '$lib/api';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import { dayText, type Cover } from '$lib/profile';
  import { session, setMe, type Me } from '$lib/session.svelte';
  import { toast } from '$lib/toast.svelte';
  import Icon from './Icon.svelte';
  import Medal from './Medal.svelte';
  import PrizeView from './PrizeView.svelte';
  import ProfileHead from './ProfileHead.svelte';
  import Progress from './Progress.svelte';
  import Sheet from './Sheet.svelte';

  let { item, onclaimed, onclose }: { item: Item; onclaimed: (page: Page) => void; onclose: () => void } = $props();
  let busy = $state(false);
  let won = $state<Prize | null>(null); // just claimed: to try on
  const me = $derived(session.me);
  const waiting = $derived(waitingPrizes(item));
  const next = $derived(item.prizes.find((p) => p.level > item.level));
  const progress = $derived(progressOf(item));
  const title = $derived(won ? prizeName(won, me?.address) : nameOf(item.key));

  const fail = (err: unknown) => toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
  async function claim() {
    busy = true;
    try {
      const r = await api<{ prizes: Prize[]; page: Page }>('/me/achievements/claim', { method: 'POST', body: { keys: [item.key] } });
      if (session.me) session.me.to_claim = Math.max(0, session.me.to_claim - 1);
      onclaimed(r.page);
      if (r.prizes.length) won = r.prizes[0];
      else {
        toast(t('ach.claimed_one', { name: nameOf(item.key) }), 'good');
        onclose();
      }
    } catch (err) {
      fail(err);
    } finally {
      busy = false;
    }
  }
  async function wear(p: Prize) {
    busy = true;
    try {
      setMe(await api<Me>('/me', { method: 'PATCH', body: { [p.kind]: p.id } }));
      toast(t('prize.worn'), 'good');
      onclose();
    } catch (err) {
      fail(err);
    } finally {
      busy = false;
    }
  }
</script>

<Sheet label={title} {onclose}>
  <button type="button" class="plain x" aria-label={t('common.close')} onclick={onclose}><Icon name="close" size="1.3em" /></button>
  {#if won && me}
    <div class="center">
      <p class="muted">{t(`prize.yours.${won.kind}`)}</p>
      <h2>{title}</h2>
    </div>
    <figure>
      <div class="card try">
        <ProfileHead small title={false} who={{ name: me.display_name, piece: me.piece, color: me.avatar_color, username: me.username, pronouns: me.pronouns, motto: null, address: me.address,
          cover: (won.kind === 'cover' ? won.id : me.cover) as Cover, frame: won.kind === 'frame' ? won.id : me.frame, house: me.house && me.house_shown, title: won.kind === 'title' ? won.id : me.title }} />
      </div>
      <figcaption class="muted">{t('ach.preview')}</figcaption>
    </figure>
    <div class="buttons">
      <button type="button" disabled={busy} onclick={() => won && wear(won)}>{t(`prize.wear.${won.kind}`)}</button>
      <button type="button" class="secondary" onclick={onclose}>{t('ach.not_now')}</button>
    </div>
  {:else}
    <div class="center">
      <Medal name={item.key} level={item.level} state={item.claim.length ? 'gold' : item.level ? 'done' : 'off'} size={112} />
      <h2>{title}</h2>
      <p class="muted">{item.level ? didOf(item) : howOf(item.key)}</p>
      {#if item.at && !item.claim.length}<p class="muted small">{t('ach.done_on', { when: dayText(item.at) })}</p>{/if}
    </div>
    {#if item.goals.length > 1}
      <p class="level">{#if item.level}<strong>{t('ach.level', { n: item.level, of: item.goals.length })}</strong>{/if}{#if levelsText(item)}<span class="muted">{levelsText(item)}</span>{/if}</p>
    {/if}
    {#if item.claim.length}
      {#if waiting.length}
        {#each waiting as p (p.id)}
          <strong>{t('ach.your_prize', { what: t(`prize.kind.${p.kind}`) })}</strong>
          <PrizeView prize={p} />
        {/each}
      {:else}<strong>{t('ach.only_medal')}</strong>{/if}
      <button type="button" class="big" disabled={busy} onclick={claim}><Icon name="gift" /> {t('ach.claim')}</button>
    {:else}
      {#if progress}
        <div class="so-far"><strong>{countText(item.key, progress.value, progress.goal)}</strong><Progress value={progress.value} goal={progress.goal} /></div>
      {:else if item.less && item.value}
        <strong class="mark">{t('ach.less', { best: item.value })}</strong>
      {/if}
      {#if next}
        <div class="next">
          <PrizeView prize={next} />
          <span><strong>{t('ach.next_prize', { level: next.level, of: item.goals.length })}</strong><br /><span class="muted">{t(`prize.named.${next.kind}`, { name: prizeName(next, me?.address) })}</span></span>
        </div>
      {/if}
      <button type="button" class="secondary big" onclick={onclose}>{t('common.close')}</button>
    {/if}
  {/if}
</Sheet>

<style>
  .x { position: absolute; top: 8px; right: 8px; width: 44px; height: 44px; z-index: 1; }
  .center { display: grid; justify-items: center; gap: 6px; text-align: center; padding: 6px 40px 0; }
  .center h2, .center p, .level { margin: 0; }
  .center h2 { font-family: var(--f-display); font-weight: var(--display-weight); font-size: 1.7rem; line-height: 1.15; }
  .level { display: grid; text-align: center; }
  .mark { text-align: center; }
  figure { margin: 0; display: grid; gap: 6px; }
  .try { padding: 0; overflow: hidden; }
  .buttons { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .big { min-height: 52px; display: inline-flex; align-items: center; justify-content: center; gap: 8px; }
  .so-far { display: grid; gap: 6px; }
  .next { display: grid; gap: 10px; padding: 12px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface); line-height: 1.35; }
</style>
