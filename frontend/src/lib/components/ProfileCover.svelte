<script lang="ts">
  /*
   * The top of a profile (v3): one of four drawings, light on the person's own colour (the ones won
   * with an achievement bring their own sky), and the strip with the colours of the board. The drawing hugs the right, so a phone cuts it on the left,
   * behind the token.
   */
  import { BOYBERRY_WORD } from '$lib/icons/boyberry-word';
  import { coverColor, type Cover } from '$lib/profile';

  let { cover, color, height = 130, strip = true }: { cover: Cover; color: string; height?: number; strip?: boolean } = $props();
  const SKY: Partial<Record<Cover, string>> = {
    farolas: 'linear-gradient(#141c38, #2b3d6b)', arcoiris: '#3f86b0', fogueiras: 'linear-gradient(#2b1a2e, #7a2f1c)', mapamundi: '#1f6f6b', catedral: '#5b3a6b',
    boyberry: 'radial-gradient(circle at 70% 60%, #2a3390, #141a46 60%)', cortina: 'repeating-linear-gradient(90deg, #fd0274 0 14px, #c20058 14px 28px)'
  };
  const back = $derived(SKY[cover] ?? coverColor(color));
  const BERRIES = [[8.4, 10], [12, 9.8], [15.6, 10], [7.4, 13.4], [10.5, 13.2], [13.6, 13.2], [16.6, 13.4], [9, 16.6], [12, 16.6], [15, 16.6], [10.5, 19.6], [13.5, 19.6]];
  const BOWS = ['#c0392b', '#e08a2e', '#ecc94b', '#4b9b5a', '#3f86b0'];
</script>

{#snippet house(x: number, w: number, h: number)}
  <path d="M{x} 130V{130 - h}l{w / 2} {-w * 0.42} {w / 2} {w * 0.42}V130z" />
  <path class="hole" d="M{x + w * 0.4} 130v-{h * 0.45}h{w * 0.2}v{h * 0.45}z" />
{/snippet}
{#snippet lamp(x: number)}
  <path class="line" d="M{x} 130V74q0-10 10-10h12" /><path d="M{x + 14} 62h16l4 11h-24z" />
{/snippet}
<!-- cx, the middle at the bottom; k, its size. The holes let the sky through -->
{#snippet church(cx: number, k: number)}
  <path fill-rule="evenodd" transform="translate({cx - 38 * k} {130 - 100 * k}) scale({k})" d="M35 0h6v7h7v6h-7v9l16 14v18l19 14v32H0V68l19-14V36l16-14v-9h-7V7h7zM30 100h16V84a8 8 0 0 0-16 0zM33 52h10V42a5 5 0 0 0-10 0z" />
{/snippet}
{#snippet flame(cx: number, k: number)}
  <path fill-rule="evenodd" transform="translate({cx - 12 * k} {133 - 22.5 * k}) scale({k})" d="M12 2q1 4 4 6.500 3 3 2.500 7a6.500 6.500 0 0 1-13 0q0-3 2.500-5 .5 2 2 2.500-1-6 2-11zM12 20.500q3-.5 3-2.500 0-2-3-4.200-2.500 2.200-2.500 4 0 2.200 2.500 2.700z" />
{/snippet}

<div class="cover" style="--cover: {back}; height: {height}px" aria-hidden="true">
  <svg viewBox="0 0 440 130" height={height} width={(440 * height) / 130} focusable="false">
    {#if cover === 'farolas'}<path style="fill: #ffe9b0" d="M400 14a19 19 0 1 0 14 31a22 22 0 0 1-14-31z" />
    {:else if cover === 'arcoiris'}
      {#each BOWS as c, i (i)}<circle cx="300" cy="150" r={142 - i * 22} style="fill: {c}" />{/each}
    {:else if cover === 'boyberry'}
      <g class="own" transform="translate(150 20) scale(3.7)">
        {#each BERRIES as [cx, cy], i (i)}<circle {cx} {cy} r="2" style="fill: #fd0274; stroke: #fffaf0; stroke-width: 0.6" />{/each}
        <path d="M12 7.6q-2.6.6-4.4-1.6 2.6-1.6 4.4.6 1.8-2.2 4.4-.6-1.8 2.2-4.4 1.6zM12 7.4q-.2-3 2.2-5" style="fill: none; stroke: #c0ed21; stroke-width: 0.9; stroke-linecap: round" />
      </g>
      <svg x="236" y="36" width="184" height="68" viewBox="17.65 -738 2634.09 972" class="word"><path d={BOYBERRY_WORD} /></svg>
    {/if}
    <g>
      {#if cover === 'vila'}
        {@render house(150, 44, 30)}{@render house(206, 36, 24)}{@render house(364, 46, 30)}
        <path d="M262 130V82l22-14V48h32v20l22 14v48zM280 48l20-17 20 17z" />
        <path class="line" d="M300 34V12M292 20h16" />
        <path class="hole" d="M291 130v-20a9 9 0 0 1 18 0v20zM295 66v-8a5 5 0 0 1 10 0v8zM274 104v-9h8v9zM318 104v-9h8v9z" />
      {:else if cover === 'ria'}
        <circle cx="384" cy="38" r="17" />
        <path d="M116 112q44-34 92-10q50-40 108-6q44-22 124 0v16z" opacity=".45" />
        <path d="M236 96h112l-18 24h-78zM262 92V74h60v18zM280 70V52h22v18z" />
        <path class="hole" d="M270 87v-7h9v7zM288 87v-7h9v7zM306 87v-7h9v7z" />
        <path class="line" d="M110 126q12-9 24 0t24 0 24 0 24 0 24 0 24 0 24 0 24 0 24 0 24 0 24 0 24 0 24 0 24 0" />
      {:else if cover === 'noite'}
        <path d="M396 18a25 25 0 1 0 17 40a29 29 0 0 1-17-40z" />
        <path d="M170 26l2.4 6.6 6.6 2.4-6.6 2.4-2.4 6.6-2.4-6.6-6.6-2.4 6.6-2.4zM262 12l2 5 5 2-5 2-2 5-2-5-5-2 5-2zM322 40l2 5 5 2-5 2-2 5-2-5-5-2 5-2zM216 52l1.6 4 4 1.6-4 1.6-1.6 4-1.6-4-4-1.6 4-1.6z" />
        {@render lamp(150)}{@render lamp(344)}
        <path d="M222 130V92h28v38zM254 130V78h34v52zM292 130V96h30v34z" />
        <path class="hole" d="M230 100h5v8h-5zM238 112h5v8h-5zM261 88h6v9h-6zM274 88h6v9h-6zM261 104h6v9h-6zM300 104h5v8h-5zM309 114h5v8h-5z" />
      {:else if cover === 'farolas'}
        {@render lamp(196)}{@render lamp(358)}{@render church(292, 0.95)}
      {:else if cover === 'fogueiras'}
        {@render flame(212, 2.5)}{@render flame(300, 4.4)}{@render flame(388, 2.5)}
      {:else if cover === 'catedral'}
        {@render church(208, 0.55)}{@render church(300, 1)}{@render church(392, 0.55)}
      {:else if cover === 'mapamundi'}
        <circle class="line" cx="280" cy="66" r="44" /><ellipse class="line" cx="280" cy="66" rx="19" ry="44" /><path class="line" d="M239 51h82M239 81h82M280 110v18M258 129h44" />
        <path class="line" d="M356 130V94h14l5-9h20l5 9h16v36" /><circle class="line" cx="385" cy="114" r="11" />
      {:else if cover === 'campus'}
        <path d="M176 130V84h214v46zM168 84l115-32 115 32z" opacity=".75" />
        <path d="M262 130V44h42v86zM258 44h50l-7-9h-36zM270 32V20h26v12zM274 18l9-13 9 13z" />
        <path class="hole" d="M275 130v-22a8 8 0 0 1 16 0v22zM188 130v-20a8 8 0 0 1 16 0v20zM212 130v-20a8 8 0 0 1 16 0v20zM236 130v-20a8 8 0 0 1 16 0v20zM314 130v-20a8 8 0 0 1 16 0v20zM338 130v-20a8 8 0 0 1 16 0v20zM362 130v-20a8 8 0 0 1 16 0v20z" />
        <circle class="hole" cx="283" cy="64" r="10" /><path class="line" d="M283 58v6l4 3" />
        <circle cx="146" cy="96" r="16" /><path class="line" d="M146 130v-24M416 130v-20" /><circle cx="416" cy="102" r="13" />
      {/if}
    </g>
  </svg>
</div>
{#if strip}<div class="strip" aria-hidden="true">{#each [1, 2, 3, 4, 5, 6, 7, 8] as n (n)}<i style="background: var(--g{n})"></i>{/each}</div>{/if}

<style>
  .cover { position: relative; overflow: hidden; background: var(--cover); }
  svg { position: absolute; right: 0; bottom: 0; display: block; }
  g { fill: #fffaf0; stroke: none; opacity: 0.42; }
  .own { opacity: 1; }
  .word { position: static; overflow: visible; }
  .word path { fill: none; stroke: #c0ed21; stroke-width: 26; stroke-linejoin: round; }
  .hole { fill: var(--cover); }
  .line { fill: none; stroke: #fffaf0; stroke-width: 5; stroke-linecap: round; stroke-linejoin: round; }
  .strip { display: grid; grid-template-columns: repeat(8, 1fr); height: 12px; border-block: 2px solid var(--text); }
  .strip i + i { border-left: 1px solid var(--text); }
</style>
