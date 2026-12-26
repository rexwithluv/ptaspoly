<script lang="ts">
  /* The premiere of v3 (#353): a few cards with a drawing, made of the game's own pieces, before the whole list. */
  import { base } from '$app/paths';
  import { t } from '$lib/i18n/index.svelte';
  import Icon from '$lib/icons/Icon.svelte';
  import { session } from '$lib/session.svelte';
  import { ui } from '$lib/theme.svelte';
  import Medal from './Medal.svelte';
  import Piece from './Piece.svelte';
  import PieceFrame from './PieceFrame.svelte';
  import ProfileCover from './ProfileCover.svelte';
  import ToneBadge from './ToneBadge.svelte';

  type Card = { key: 'boyberry' | 'square' | 'profile' | 'medals' | 'practice' | 'door'; href: string | null };
  // each one takes you there, if you have an account
  const cards = $derived(([
    { key: 'boyberry', href: '/games/new?board=boyberry' }, { key: 'square', href: '/' }, { key: 'profile', href: '/profile' },
    { key: 'medals', href: '/achievements' }, { key: 'practice', href: '/help' }, { key: 'door', href: '/friends' }
  ] as Card[]).filter((c) => c.key !== 'boyberry' || !ui.hide_adult));
</script>

{#snippet drawing(key: Card['key'])}
  {#if key === 'boyberry'}<ProfileCover cover="boyberry" color="#141a46" height={128} strip={false} />
  {:else if key === 'square'}
    <ProfileCover cover="vila" color="#3f7fa6" height={128} strip={false} />
    <span class="stand"><Piece piece="octopus" color="#366c29" size={46} ring title="" /><Piece piece="scallop" color="#8c1c2c" size={46} ring title="" /><Piece piece="umbrella" color="#1f3b7a" size={46} ring title="" /></span>
  {:else if key === 'profile'}
    <ProfileCover cover="ria" color="#1f6f6b" height={128} strip={false} />
    <span class="mid"><PieceFrame frame="flames" piece="bagpipe" color="#8c1c2c" size={62} /></span>
  {:else if key === 'medals'}<span class="mid paper"><Medal name="church" state="gold" size={58} /><Medal name="night_owl" state="gold" size={72} /><Medal name={null} state="off" size={58} /></span>
  {:else if key === 'practice'}<span class="mid paper"><Icon name="bot" size="50px" /><Icon name="dice" size="66px" /><Icon name="bot" size="50px" /></span>
  {:else}<span class="mid red"><Icon name="people" size="80px" /></span>{/if}
{/snippet}

<ul class="cards">
  {#each cards as c (c.key)}
    <li>
      <div class="art" aria-hidden="true">{@render drawing(c.key)}</div>
      <div class="text">
        <h3>{#if session.me && c.href}<a href="{base}{c.href}">{t(`v3.${c.key}`)}</a>{:else}{t(`v3.${c.key}`)}{/if}</h3>
        {#if c.key === 'boyberry'}<ToneBadge tone="adult" />{/if}
        <p>{t(`v3.${c.key}.text`)}</p>
      </div>
    </li>
  {/each}
</ul>

<style>
  .cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 230px), 1fr)); gap: 14px; margin: 14px 0 0; padding: 0; list-style: none; }
  li { position: relative; display: flex; flex-direction: column; border: 1.5px solid var(--line); border-radius: var(--radius-sm); overflow: hidden; background: var(--surface-2); }
  .art { position: relative; height: 128px; overflow: hidden; border-bottom: 1.5px solid var(--line); }
  .stand, .mid { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; gap: 12px; }
  .stand { align-items: flex-end; padding-bottom: 8px; }
  .paper { background: var(--surface); }
  .red { background: var(--accent); color: var(--accent-ink); --icon-fill: transparent; --icon-2: var(--accent); }
  .text { padding: 10px 14px 14px; }
  h3 { margin: 0 0 4px; font-size: 1.1rem; }
  h3 a { color: var(--text); }
  /* the whole card is the link */
  h3 a::after { content: ''; position: absolute; inset: 0; }
  li:has(a:hover) { border-color: var(--accent); }
  p { margin: 4px 0 0; line-height: 1.35; }
</style>
