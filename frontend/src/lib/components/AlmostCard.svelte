<script lang="ts">
  /* «Te falta poco» (v3): the achievements you are nearest to, on your profile, on «Logros» and on the home of a wide screen. Touching one opens it. */
  import { base } from '$app/paths';
  import { countText, isItem, nameOf, type Almost, type Item, type Page } from '$lib/achievements';
  import { api, ApiError } from '$lib/api';
  import { errorMessage, t } from '$lib/i18n/index.svelte';
  import { toast } from '$lib/toast.svelte';
  import AchievementSheet from './AchievementSheet.svelte';
  import Icon from './Icon.svelte';
  import Medal from './Medal.svelte';
  import Progress from './Progress.svelte';

  /** `onopen`: whoever has the whole list already opens it there */
  let { almost, link = false, onopen }: { almost: Almost[]; link?: boolean; onopen?: (key: string) => void } = $props();
  let open = $state<Item | null>(null);
  let page: Page | null = null; // the whole list, asked for once, on touching the first one
  let asking = false;

  async function show(key: string) {
    if (asking) return;
    asking = true;
    try {
      page ??= await api<Page>('/me/achievements');
      open = page.families.flatMap((f) => f.items).filter(isItem).find((i) => i.key === key) ?? null;
    } catch (err) {
      toast(errorMessage(err instanceof ApiError ? err.code : undefined), 'error');
    } finally {
      asking = false;
    }
  }
</script>

<section class="card" aria-labelledby="h-almost">
  <h2 id="h-almost">{t('ach.almost')}</h2>
  <ul>
    {#each almost as a (a.key)}
      <li><button type="button" class="plain" aria-haspopup="dialog" onclick={() => (onopen ?? show)(a.key)}>
        <Medal name={a.key} state="off" size={52} />
        <span class="what"><strong>{nameOf(a.key)}</strong><span class="muted">{countText(a.key, a.value, a.goal)}</span><Progress value={a.value} goal={a.goal} /></span>
        <Icon name="next" />
      </button></li>
    {/each}
  </ul>
  {#if link}<a class="btn secondary small" href="{base}/achievements">{t('ach.see_mine')}</a>{/if}
</section>

{#if open}<AchievementSheet item={open} onclaimed={(now) => (page = now)} onclose={() => (open = null)} />{/if}

<style>
  h2 { margin: 0 0 10px; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 270px), 1fr)); gap: 14px 24px; }
  button { display: grid; grid-template-columns: 52px minmax(0, 1fr) auto; gap: 14px; align-items: center; width: 100%; border-radius: var(--radius-sm); color: var(--text); font-weight: 400; text-align: left; }
  button:hover strong { text-decoration: underline; }
  .what { display: grid; gap: 3px; }
  .btn { margin-top: 14px; }
</style>
