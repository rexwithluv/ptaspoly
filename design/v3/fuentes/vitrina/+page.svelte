<script lang="ts">
  /* Bench for the pictures: never part of the app. ?q=vitrina|todos|comparar & v=a|b|c|no */
  import { page } from '$app/state';
  import { howOf, nameOf } from '$lib/achievements';
  import { api } from '$lib/api';
  import Icon from '$lib/components/Icon.svelte';
  import Medal from '$lib/components/Medal.svelte';
  import Piece from '$lib/components/Piece.svelte';
  import ProfileHead from '$lib/components/ProfileHead.svelte';
  import Sheet from '$lib/components/Sheet.svelte';
  import { t } from '$lib/i18n/index.svelte';
  import { session } from '$lib/session.svelte';
  import Cards from './Cards.svelte';
  import Grupos from './Grupos.svelte';
  import Vitrina from './Vitrina.svelte';

  const q = page.url.searchParams.get('q');
  const v = page.url.searchParams.get('v') ?? 'a';
  let data = $state<any>(null);
  api('/friends/x/profile').then((d) => (data = d));
  const FAM: Record<string, string[]> = {
    clock: ['night_owl', 'late_nights', 'table_hours', 'at_once', 'on_time'],
    bricks: ['first_deed', 'whole_street', 'houses', 'church', 'transports', 'utilities'],
    money: ['rents', 'madrid_rent', 'close_win', 'trades', 'gift', 'penniless'],
    night: ['streetlights', 'taxi', 'tip', 'prayer', 'unanswered'],
    winning: ['winner', 'thrashing', 'ruined', 'silver'], people: ['full_table', 'inseparable'], boards: ['globetrotter']
  };
  const groups = $derived(Object.entries(FAM).map(([id, keys]) => ({ title: id === 'people' ? 'Su gente' : t(`ach.family.${id}`), items: keys.map((k) => data?.medals.all.find((a: any) => a.key === k)).filter(Boolean) })));
  const secrets = $derived(data?.medals.all.filter((a: any) => !a.key).length ?? 0);
  const both = $derived(data?.medals.all.filter((a: any) => a.mine).length ?? 0);
  const one = $derived(v === 'no' ? 'silver' : 'trades');
  const it = $derived(data?.medals.all.find((a: any) => a.key === one));
  const line = (a: any) => (a.of > 1 ? `Nivel ${a.level} de ${a.of}` : howOf(a.key));
</script>

{#snippet person(p: any)}
  <section class="card top"><ProfileHead who={p}><button type="button" class="challenge"><Icon name="dice" /> {t('profile.challenge')}</button><button type="button" class="secondary icon-only" aria-label="Más"><Icon name="more" /></button></ProfileHead></section>
{/snippet}
{#snippet vitrina()}<Vitrina m={data.medals} v={q === 'vitrina' ? v : 'a'} />{/snippet}
{#snippet back(to: string)}<a class="back" href="/friends"><Icon name="back" /><span>{to}</span></a>{/snippet}

{#if data && session.me}
  <div class="container stack profile" data-listo>
    {#if q === 'vitrina' || (q === 'todos' && v === 'b')}
      {@render back('Amigas')}
      {@render person(data.person)}
      <Cards bind:data {vitrina} />
    {:else}
      {@render back('Uxía')}
      <header><h1>Logros de Uxía</h1>
        <p class="muted">{data.medals.count} de {data.medals.total} conseguidos{q === 'comparar' && v === 'b' ? ` · ${both} en común` : ''}</p></header>
      {#if q === 'todos' && v === 'c'}
        <div class="tabs tabline" role="tablist">{#each groups as g, i (g.title)}<button type="button" class="tab" role="tab" aria-selected={i === 0}>{g.title} <span class="n">{g.items.length}</span></button>{/each}<button type="button" class="tab" role="tab" aria-selected="false">Secretos <span class="n">{secrets}</span></button></div>
        <ul class="list card">{#each groups[0].items as a (a.key)}<li><Medal name={a.key} size={56} /><span><strong>{nameOf(a.key)}</strong><span class="small muted">{line(a)}</span></span></li>{/each}</ul>
      {:else}
        {#if q === 'comparar' && v === 'b'}<p class="legend"><Piece piece={session.me.piece} color={session.me.avatar_color} size={26} ring title="" /> Tu ficha está en los que también tienes tú.</p>{/if}
        <Grupos {groups} {secrets} two both={q === 'comparar' && v === 'b'} />
      {/if}
    {/if}
  </div>

  {#if q === 'todos' && v === 'b'}
    <Sheet label="Logros de Uxía" onclose={() => {}}>
      <div class="head"><h2>Logros de Uxía</h2><button type="button" class="plain x" aria-label="Cerrar"><Icon name="close" size="1.3em" /></button></div>
      <Grupos {groups} {secrets} />
    </Sheet>
  {:else if q === 'comparar' && (v === 'a' || v === 'no')}
    <Sheet label={nameOf(one)} onclose={() => {}}>
      <button type="button" class="plain x abs" aria-label="Cerrar"><Icon name="close" size="1.3em" /></button>
      <div class="center"><Medal name={one} size={112} /><h2 class="big">{nameOf(one)}</h2><p class="muted">{howOf(one)}</p></div>
      <div class="two">
        <div class="who"><Piece piece={data.person.piece} color={data.person.color} size={40} ring title="" /><span><strong>Uxía lo tiene</strong>{#if it.of > 1}<span class="muted">Nivel {it.level} de {it.of}</span>{/if}</span></div>
        <div class="who" class:not={v === 'no'}><Piece piece={session.me.piece} color={session.me.avatar_color} size={40} ring title="" /><span><strong>{v === 'no' ? 'Aún no lo tienes' : 'Tú también lo tienes'}</strong><span class="muted">{v === 'no' ? 'Vas por 1 de 3' : 'Nivel 1 de 3'}</span></span></div>
      </div>
      <button type="button" class="secondary">{t('common.close')}</button>
    </Sheet>
  {/if}
{/if}

<style>
  .profile { max-width: 720px; }
  .top { padding: 0; }
  .top :global(.cover) { border-radius: calc(var(--radius) - 2px) calc(var(--radius) - 2px) 0 0; }
  .challenge { flex: 1; display: inline-flex; align-items: center; justify-content: center; gap: 8px; }
  .back { display: flex; align-items: center; gap: 6px; width: fit-content; min-height: 44px; margin-top: -8px; color: var(--text); text-decoration: none; font-weight: 700; }
  .back + :global(*) { margin-top: 0; }
  header h1, header p, .head h2 { margin: 0; }
  header { margin-bottom: 18px; }
  .head { margin-bottom: 6px; display: flex; align-items: center; justify-content: space-between; }
  .x { flex: none; width: 44px; height: 44px; margin: -8px -8px -8px 0; }
  .abs { position: absolute; top: 16px; right: 16px; z-index: 1; }
  .n { font-weight: 400; margin-left: 4px; }
  .tab { white-space: nowrap; }
  .list { list-style: none; margin-top: 14px; padding: 4px 16px; }
  .list li { display: flex; align-items: center; gap: 14px; padding: 11px 0; }
  .list li + li { border-top: 1px solid var(--line); }
  .list li > span:last-child { display: grid; gap: 2px; line-height: 1.25; }
  .legend { display: flex; align-items: center; gap: 10px; margin: 0 0 20px; }
  .center { display: grid; justify-items: center; gap: 6px; text-align: center; padding: 6px 40px 0; }
  .center h2, .center p { margin: 0; }
  .big { font-family: var(--f-display); font-weight: var(--display-weight); font-size: 1.7rem; line-height: 1.15; }
  .two { display: grid; gap: 8px; }
  .who { display: flex; align-items: center; gap: 12px; padding: 10px 12px; border: 1px solid var(--line); border-radius: var(--radius-sm); background: var(--surface); }
  .who > span { display: grid; line-height: 1.25; }
  .not { border-style: dashed; border-color: var(--control); background: none; }
  @media (min-width: 900px) { .profile { max-width: 1000px; } }
</style>
