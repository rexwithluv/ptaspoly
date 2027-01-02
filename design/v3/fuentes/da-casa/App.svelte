<script>
  import CheckRow from '$lib/components/CheckRow.svelte';
  import Medal from '$lib/components/Medal.svelte';
  import IconSprite from '$lib/icons/IconSprite.svelte';
  import Head from './Head.svelte';
  let given = $state(true), shown = $state(true), skin = $state('tradicional'), dark = $state(false), gl = $state(true), titled = $state(true);
  let got = $state('gold');
  $effect(() => { const d = document.documentElement.dataset; d.skin = skin; d.mode = dark ? 'dark' : 'light'; });
  const on = $derived(given && shown);
  const name = $derived(gl ? 'Da casa' : 'De la casa');
  const V = [['d', 'La elegida: la cinta', 'Separada del título, aunque lleve uno.']];
  const how = $derived((n) => gl ? `Xoga ${n} quendas co xogo en galego. Din pola rúa que unha vella, no tempo de Franco, meteu a pata dun banco por algún sitio raro.` : `Juega ${n} turnos con el juego en gallego. Dicen por la calle que una vieja, en los tiempos de Franco, metió la pata de un banco por algún sitio raro.`);
</script>

<IconSprite />
<div class="bar">
  <label>Tema <select bind:value={skin}><option value="tradicional">Tradicional</option><option value="casina">Casiña</option><option value="burbuja">Burbuja</option><option value="rua">Rúa</option></select></label>
  <label class="in"><input type="checkbox" bind:checked={dark} /> Modo oscuro</label>
  <label class="in"><input type="checkbox" bind:checked={gl} /> En gallego</label>
</div>
<main>
  <h1>1. La marca para gente especial</h1>
  <div class="two">
    <section class="card"><h2>Lo que ves tú, en Administración</h2><CheckRow label="Uxía es «{name}»" help="Solo lo puede cambiar la administración." checked={given} onchange={(x) => (given = x)} /></section>
    <section class="card"><h2>Lo que ve Uxía, en «Editar perfil»</h2>
      {#if given}<CheckRow label="Mostrar «{name}» en mi perfil" help="Si lo quitas, nadie lo ve, pero lo sigues teniendo." checked={shown} onchange={(x) => (shown = x)} />
      {:else}<p class="muted">Nada: a quien no tiene la marca no le sale esta opción.</p>{/if}</section>
  </div>
  <p role="status"><strong>{on ? 'Ahora mismo la marca se ve.' : 'Ahora mismo la marca no se ve.'}</strong></p>
  <label class="in" style="margin-bottom:16px"><input type="checkbox" bind:checked={titled} /> Uxía lleva también un título ganado con un logro</label>
  <div class="two">{#each V as [v, title, why] (v)}<section><h2>{title}</h2><p class="muted why">{why}</p><Head {v} {on} {name} {gl} title={titled ? (gl ? 'Trasnoitadora' : 'Trasnochadora') : ''} /></section>{/each}</div>

  <h1>2. El logro por jugar en gallego</h1>
  <div class="bar2" role="radiogroup" aria-label="Estado del logro">
    {#each [['off', 'Sin conseguir (secreto)'], ['gold', 'Por reclamar'], ['done', 'Conseguido']] as [k, l] (k)}<label class="in"><input type="radio" name="got" value={k} bind:group={got} /> {l}</label>{/each}
  </div>
  <div class="two">
    {#each [['cona_a', 'Nivel 1', 'La vieja del pañuelo.', 50], ['cona_b', 'Nivel 2', 'La vieja se anima a hablar.', 500]] as [k, title, why, n] (k)}
      <section><h2>{title}</h2><p class="muted why">{why}</p>
        <div class="card ach"><Medal name={got === 'off' ? null : k} state={got} size={132} dot={got === 'gold'} />
          <h3>{got === 'off' ? (gl ? 'Segredo' : 'Secreto') : 'Porque me sae da cona'}</h3>
          <p class="muted">{got === 'off' ? (gl ? 'Xa o verás' : 'Ya lo verás') : how(n)}</p>
          {#if got !== 'off'}<div class="sizes"><Medal name={k} state={got} size={78} /><Medal name={k} state={got} size={56} /><span class="muted small">En la vitrina y en la lista</span></div>{/if}
        </div></section>
    {/each}
  </div>

  <h1>3. Medallas que cambian al subir de nivel</h1>
  <p class="muted why">Tres ejemplos. El nivel 1 es siempre el dibujo de ahora.</p>
  <div class="three">
    {#each [['houses', 'Febre do ladrillo', 'Fiebre del ladrillo', ['10', '50', '200'], 'casiñas'], ['winner', 'Gañei eu', 'Gañei eu', ['1', '10', '50'], gl ? 'vitorias' : 'victorias'], ['late_nights', 'Trasnoitar é vivir', 'Trasnochar es vivir', ['5', '15', '40'], gl ? 'noites' : 'noches']] as [k, g, e, goals, unit] (k)}
      <section class="card"><h2>{gl ? g : e}</h2><div class="levels">{#each goals as n, i (i)}<div><Medal name="{k}_{i + 1}" state="done" size={92} /><Medal name="{k}_{i + 1}" state="gold" size={56} /><strong>{gl ? 'Nivel' : 'Nivel'} {i + 1}</strong><span class="small muted">{n} {n === '1' ? (gl ? 'vitoria' : 'victoria') : unit}</span></div>{/each}</div></section>
    {/each}
  </div>
</main>

<style>
  .bar { position: sticky; top: 0; z-index: 5; display: flex; flex-wrap: wrap; align-items: center; gap: 8px 24px; padding: 10px 24px; background: var(--surface); border-bottom: 2px solid var(--text); }
  .bar label { display: flex; align-items: center; gap: 8px; margin: 0; }
  .bar select { width: auto; }
  .in { display: inline-flex; align-items: center; gap: 8px; }
  .in input { width: 22px; height: 22px; margin: 0; }
  .bar2 { display: flex; flex-wrap: wrap; gap: 8px 24px; margin-bottom: 16px; }
  main { max-width: 1240px; margin: 0 auto; padding: 12px 24px 60px; }
  h1 { margin: 28px 0 14px; }
  h2 { margin: 0 0 4px; font-size: 1.2rem; }
  .why { margin: 0 0 10px; }
  .two { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(340px, 100%), 1fr)); gap: 20px; }
  .three { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(340px, 100%), 1fr)); gap: 20px; }
  .levels { display: grid; grid-template-columns: repeat(3, 1fr); margin-top: 12px; }
  .levels div { display: grid; justify-items: center; gap: 6px; text-align: center; }
  .ach { display: grid; justify-items: center; gap: 8px; text-align: center; padding: 24px; }
  .ach h3 { margin: 4px 0 0; font-family: var(--f-display); font-weight: var(--display-weight); font-size: 1.7rem; line-height: 1.15; }
  .ach p { margin: 0; max-width: 40ch; }
  .sizes { display: flex; align-items: center; gap: 14px; margin-top: 10px; }
</style>
