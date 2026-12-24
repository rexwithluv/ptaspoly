<script lang="ts">
  /* «Te falta poco» (v3): the achievements you are nearest to, on your profile and on the home of a wide screen. */
  import { base } from '$app/paths';
  import { countText, nameOf, type Almost } from '$lib/achievements';
  import { t } from '$lib/i18n/index.svelte';
  import Medal from './Medal.svelte';
  import Progress from './Progress.svelte';

  let { almost, link = false }: { almost: Almost[]; link?: boolean } = $props();
</script>

<section class="card" aria-labelledby="h-almost">
  <h2 id="h-almost">{t('ach.almost')}</h2>
  <ul>
    {#each almost as a (a.key)}
      <li>
        <Medal name={a.key} state="off" size={52} />
        <div><strong>{nameOf(a.key)}</strong><span class="muted">{countText(a.key, a.value, a.goal)}</span><Progress value={a.value} goal={a.goal} /></div>
      </li>
    {/each}
  </ul>
  {#if link}<a class="btn secondary small" href="{base}/achievements">{t('ach.see_mine')}</a>{/if}
</section>

<style>
  h2 { margin: 0 0 10px; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 14px; }
  li { display: grid; grid-template-columns: 52px minmax(0, 1fr); gap: 14px; align-items: center; }
  li > div { display: grid; gap: 3px; }
  .btn { margin-top: 14px; }
</style>
