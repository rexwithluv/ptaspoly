<script lang="ts">
  /* What a prize looks like (v3): the cover by itself, your token in its frame, or your name with the title. */
  import { prizeName, type Prize } from '$lib/achievements';
  import type { Cover } from '$lib/profile';
  import { session } from '$lib/session.svelte';
  import PieceFrame from './PieceFrame.svelte';
  import ProfileCover from './ProfileCover.svelte';

  let { prize }: { prize: Prize } = $props();
  const me = $derived(session.me);
</script>

{#if me}
  {#if prize.kind === 'cover'}<div class="cover-box"><ProfileCover cover={prize.id as Cover} color={me.avatar_color} height={96} /></div>
  {:else if prize.kind === 'frame'}<div class="center" aria-hidden="true"><PieceFrame frame={prize.id} piece={me.piece} color={me.avatar_color} size={104} /></div>
  {:else}<p class="named"><span class="name">{me.display_name}</span><span class="title">{prizeName(prize, me.address)}</span></p>{/if}
{/if}

<style>
  .cover-box { border: 2px solid var(--text); border-bottom: 0; border-radius: var(--radius-sm); overflow: hidden; }
  .center { display: grid; place-items: center; }
  .named { display: grid; margin: 0; padding: 10px 14px; border: 2px solid var(--text); border-radius: var(--radius-sm); background: var(--surface); text-align: left; }
  .name { font-family: var(--f-display); font-weight: var(--display-weight); font-size: 1.4rem; line-height: 1.2; overflow-wrap: anywhere; }
  .title { color: var(--accent); font-style: italic; font-weight: 700; }
</style>
