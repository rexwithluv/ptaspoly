<script lang="ts">
  /* One achievement of a profile (v3): how it is done, how far they got and, on somebody else's, how you stand. */
  import { howOf, levelsText, mineOf, nameOf, type Item, type Medal as Won } from '$lib/achievements';
  import { t } from '$lib/i18n/index.svelte';
  import type { ProfilePerson } from '$lib/profile';
  import { session } from '$lib/session.svelte';
  import Icon from './Icon.svelte';
  import Medal from './Medal.svelte';
  import Piece from './Piece.svelte';
  import Sheet from './Sheet.svelte';

  let { medal, who, mine, onclose }: {
    medal: Won;
    /** whose it is; null on your own profile */
    who: ProfilePerson | null;
    /** yours of the same one: undefined while it is being asked, null when it could not be known */
    mine: Item | null | undefined; onclose: () => void;
  } = $props();
  const title = $derived(medal.key ? nameOf(medal.key) : t('ach.secret'));
  const levels = $derived((medal.of ?? 1) > 1 ? t('ach.level', { n: medal.level, of: medal.of }) : '');
  const you = $derived(mine ? mineOf(mine) : null);
</script>

<Sheet label={title} {onclose}>
  <button type="button" class="plain x" aria-label={t('common.close')} onclick={onclose}><Icon name="close" size="1.3em" /></button>
  <div class="center">
    <Medal name={medal.key} level={medal.level} state="gold" size={112} />
    <h2>{title}</h2>
    <p class="muted">{medal.key ? howOf(medal.key, medal.level) : t('showcase.secret_help')}</p>
    {#if !who && levels}<p><strong>{levels}</strong></p>{/if}
    {#if who && mine && levelsText(mine)}<p class="muted small">{levelsText(mine)}</p>{/if}
  </div>
  {#if who && medal.key}
    <div class="row"><Piece piece={who.piece} color={who.color} size={40} ring title="" /><p><strong>{t('showcase.theirs', { name: who.name })}</strong>{#if levels}<span class="muted">{levels}</span>{/if}</p></div>
    {#if mine !== null && session.me}
      <!-- its place is kept while it is being asked, so nothing jumps -->
      <div class="row" class:not={you && !you.got} class:asking={!you} aria-live="polite"><Piece piece={session.me.piece} color={session.me.avatar_color} size={40} ring title="" /><p>{#if you}<strong>{t(you.got ? 'showcase.yours' : 'showcase.not_yours')}</strong>{#if you.line}<span class="muted">{you.line}</span>{/if}{/if}</p></div>
    {/if}
  {/if}
  <button type="button" class="secondary" onclick={onclose}>{t('common.close')}</button>
</Sheet>

<style>
  .x { position: absolute; top: 8px; right: 8px; width: 44px; height: 44px; z-index: 1; }
  .center { display: grid; justify-items: center; gap: 6px; text-align: center; padding: 6px 40px 0; }
  h2, p { margin: 0; }
  h2 { font-family: var(--f-display); font-weight: var(--display-weight); font-size: 1.7rem; line-height: 1.15; }
  .row { display: flex; align-items: center; gap: 12px; min-height: 66px; padding: 8px 12px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface); }
  .row p { display: grid; line-height: 1.3; min-width: 0; overflow-wrap: anywhere; }
  /* not only by its colour: the words say it too */
  .not { border-style: dashed; border-color: var(--control); background: none; }
  .asking { visibility: hidden; }
</style>
