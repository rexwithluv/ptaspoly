<script lang="ts">
  /*
   * The top of a profile (v3): one of four drawings, light on the person's own colour, and the
   * strip with the colours of the board. The drawing hugs the right, so a phone cuts it on the left,
   * behind the token.
   */
  import { coverColor, type Cover } from '$lib/profile';

  let { cover, color, height = 130, strip = true }: { cover: Cover; color: string; height?: number; strip?: boolean } = $props();
  const back = $derived(coverColor(color));
</script>

{#snippet house(x: number, w: number, h: number)}
  <path d="M{x} 130V{130 - h}l{w / 2} {-w * 0.42} {w / 2} {w * 0.42}V130z" />
  <path class="hole" d="M{x + w * 0.4} 130v-{h * 0.45}h{w * 0.2}v{h * 0.45}z" />
{/snippet}
{#snippet lamp(x: number)}
  <path class="line" d="M{x} 130V74q0-10 10-10h12" /><path d="M{x + 14} 62h16l4 11h-24z" />
{/snippet}

<div class="cover" style="--cover: {back}; height: {height}px" aria-hidden="true">
  <svg viewBox="0 0 440 130" height={height} width={(440 * height) / 130} focusable="false">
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
      {:else}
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
  .hole { fill: var(--cover); }
  .line { fill: none; stroke: #fffaf0; stroke-width: 5; stroke-linecap: round; stroke-linejoin: round; }
  .strip { display: grid; grid-template-columns: repeat(8, 1fr); height: 12px; border-block: 2px solid var(--text); }
  .strip i + i { border-left: 1px solid var(--text); }
</style>
