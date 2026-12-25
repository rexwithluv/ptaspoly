<script lang="ts">
  import Icon from '$lib/icons/Icon.svelte';
  import { groupColor } from '$lib/squares';
  import board from './board.json';
  const b = board as any;
  let { id, tag = '', btn = 'quitar' }: { id: string; tag?: string; btn?: string } = $props();
  const s = b.squares.find((x: any) => x.id === id), g = b.groups.find((x: any) => x.id === s.group);
</script>
<li class="it" class:gone={tag === 'quitada'} style="--c:{groupColor(b, s.group)}">
  <span class="n"><b>{s.name.es}</b><span class="small muted">{g?.name.es} · {s.price} ptas</span></span>
  {#if tag}<span class="tag" class:out={tag === 'quitada'}><Icon name={tag === 'quitada' ? 'close' : 'check'} size="1em" />{tag}</span>{/if}
  {#if btn === 'quitar'}<button class="secondary small x" aria-label="Quitar {s.name.es}"><Icon name="close" size="1.1em" /></button>
  {:else if btn === 'deshacer'}<button class="secondary small">Deshacer</button>{/if}
</li>
<style>
  .it { display: flex; align-items: center; gap: 8px; min-height: 52px; padding: 4px 6px 4px 14px; position: relative; overflow: hidden; border: 1.5px solid var(--line); border-radius: var(--radius-sm); background: var(--surface); }
  .it::before { content: ''; position: absolute; inset: 0 auto 0 0; width: 7px; background: var(--c); }
  .n { flex: 1; min-width: 0; display: grid; line-height: 1.25; } .gone { border-style: dashed; background: none; } .gone b { text-decoration: line-through; }
  .tag { display: inline-flex; align-items: center; gap: 4px; font-size: .78rem; font-weight: 800; color: var(--good); white-space: nowrap; } .out { color: var(--bad); }
  .x { min-width: 44px; padding: 0; display: grid; place-items: center; }
</style>
