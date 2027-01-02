<script lang="ts">
  /* All of somebody's achievements by families. `both`: with your token on the ones you have too. */
  import { nameOf } from '$lib/achievements';
  import Medal from '$lib/components/Medal.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import { session } from '$lib/session.svelte';
  import Pips from './Pips.svelte';
  let { groups, secrets, both = false, two = false }: { groups: { title: string; items: any[] }[]; secrets: number; both?: boolean; two?: boolean } = $props();
</script>

<div class="groups" class:two>
  {#each groups as g (g.title)}
    <section>
      <div class="line"><h2>{g.title}</h2><span class="muted">{g.items.length}</span></div>
      <ul>
        {#each g.items as a (a.key)}
          <li><span class="m"><Medal name={a.key} size={66} />{#if both && a.mine && session.me}<span class="me"><Piece piece={session.me.piece} color={session.me.avatar_color} size={26} ring title="" /></span>{/if}</span><strong>{nameOf(a.key)}</strong><Pips {a} /></li>
        {/each}
      </ul>
    </section>
  {/each}
  {#if secrets}
    <section>
      <div class="line"><h2>Secretos</h2><span class="muted">{secrets}</span></div>
      <p class="sec"><Medal name={null} size={66} /><span><strong>{secrets} que aún no conoces</strong><br /><span class="small muted">Cuando consigas uno, verás aquí cuál es.</span></span></p>
    </section>
  {/if}
</div>

<style>
  .groups { display: grid; gap: 26px; }
  .line { display: flex; align-items: baseline; justify-content: space-between; padding-bottom: 4px; border-bottom: 2px solid var(--text); }
  h2 { margin: 0; }
  ul { list-style: none; margin: 16px 0 0; padding: 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px 8px; }
  li { display: grid; justify-items: center; align-content: start; gap: 5px; text-align: center; line-height: 1.2; overflow-wrap: break-word; hyphens: auto; }
  li strong { font-size: 0.98rem; }
  .m { position: relative; }
  .me { position: absolute; right: -9px; bottom: -4px; line-height: 0; }
  .sec { display: flex; align-items: center; gap: 14px; margin: 16px 0 0; line-height: 1.3; }
  @media (min-width: 900px) { .two { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 30px 44px; } }
</style>
