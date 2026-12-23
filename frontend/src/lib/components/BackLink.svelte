<script lang="ts">
  /** «Volver», above the title: an arrow and the name of where it goes (#299, lib/back.ts). */
  import { base } from '$app/paths';
  import { page } from '$app/state';
  import { backFrom, type BackTo } from '$lib/back';
  import { t } from '$lib/i18n/index.svelte';
  import { session } from '$lib/session.svelte';
  import Icon from './Icon.svelte';

  // a page with pages inside (Ajustes, on a phone) says where its own go
  let { to: given }: { to?: BackTo } = $props();
  const to = $derived(given ?? backFrom(page.url.pathname.slice(base.length), !!session.me));
</script>

<!-- not before knowing whether there is a session: it would say one place and then another -->
<a class="back" href="{base}{to.path}" style:visibility={session.loaded ? undefined : 'hidden'}>
  <Icon name="back" /><span><span class="vh">{t('nav.back_to')} </span>{t(to.label)}</span>
</a>

<style>
  .back { display: flex; align-items: center; gap: 6px; width: fit-content; min-height: 44px; margin-top: -8px; padding-right: 8px; color: var(--text); text-decoration: none; font-weight: 700; }
  .back:hover { text-decoration: underline; }
  /* the title right under it, whatever the page puts between its blocks */
  .back + :global(*) { margin-top: 0; }
  .vh { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
