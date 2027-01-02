<script lang="ts">
  /* Ideas for somebody else's showcase: a = shelf, b = three rows, c = shelf and the rest in small. */
  import { howOf, nameOf } from '$lib/achievements';
  import Icon from '$lib/components/Icon.svelte';
  import Medal from '$lib/components/Medal.svelte';
  import type { Profile } from '$lib/profile';
  import Pips from './Pips.svelte';
  let { m, v }: { m: NonNullable<Profile['medals']>; v: string } = $props();
  const wide = window.innerWidth >= 900;
  const cols = wide ? 9 : 7;
  const rest = $derived(m.all.filter((a) => a.key && !m.showcase.some((s) => s.key === a.key)).slice(0, cols * 2 - 1));
  const more = $derived(m.count - m.showcase.length - rest.length);
  const line = (a: any) => (!a.key ? 'Aún no lo conoces' : a.of > 1 ? `Nivel ${a.level} de ${a.of}` : howOf(a.key).split('. ')[0].replace(/\.$/, ''));
</script>

<section class="card">
  <div class="title"><h2>Vitrina</h2><span class="muted">{m.count} logros</span></div>
  {#if v === 'b'}
    <ul class="rows">
      {#each m.showcase as a, i (i)}<li><Medal name={a.key} state="gold" size={60} /><span><strong>{a.key ? nameOf(a.key) : 'Secreto'}</strong><span class="small muted">{line(a)}</span></span></li>{/each}
    </ul>
  {:else}
    <ul class="shelf">
      {#each m.showcase as a, i (i)}
        <li><Medal name={a.key} state="gold" size={wide ? 84 : 76} /><i class="plank"></i><strong>{a.key ? nameOf(a.key) : 'Secreto'}</strong><Pips {a} /></li>
      {/each}
    </ul>
    {#if v === 'c'}
      <ul class="mini" style="--n: {cols}">
        {#each rest as a, i (i)}<li><Medal name={a.key} size={36} /></li>{/each}
        <li class="more">+{more}</li>
      </ul>
    {/if}
  {/if}
  <button type="button" class="secondary all"><Icon name="trophy" /> Ver sus logros</button>
</section>

<style>
  ul { list-style: none; margin: 0; padding: 0; }
  h2 { margin: 0; }
  .title { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; }
  .shelf { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); margin-top: 16px; }
  .shelf li { display: grid; justify-items: center; align-content: start; text-align: center; line-height: 1.2; gap: 6px; }
  .shelf strong { padding: 2px 4px 0; overflow-wrap: break-word; hyphens: auto; }
  /* one plank for the three: each holds its piece of it */
  .plank { width: 100%; height: 11px; margin-top: -7px; background: var(--accent); border: 2px solid var(--text); border-inline-width: 0; }
  li:first-child .plank { border-left-width: 2px; border-radius: 3px 0 0 3px; }
  li:last-child .plank { border-right-width: 2px; border-radius: 0 3px 3px 0; }
  .rows { margin-top: 8px; }
  .rows li { display: flex; align-items: center; gap: 14px; padding: 10px 0; }
  .rows li + li { border-top: 1px solid var(--line); }
  .rows li > span:last-child { display: grid; gap: 2px; line-height: 1.25; }
  .mini { display: grid; grid-template-columns: repeat(var(--n), 1fr); gap: 8px; justify-items: center; margin-top: 16px; padding-top: 14px; border-top: 1px solid var(--line); }
  .more { align-self: center; font-weight: 700; }
  .all { display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; margin-top: 16px; }
</style>
