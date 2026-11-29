<script lang="ts">
  import { reducedMotion, ui } from '$lib/theme.svelte';

  /** The dice: cubes that tumble with the 3D board, flat faces that shuffle with the 2D one. */
  let { roll, rolling = 0 }: { roll: [number, number] | null; rolling?: number } = $props();
  const PIPS: Record<number, number[]> = { 1: [5], 2: [1, 9], 3: [1, 5, 9], 4: [1, 3, 7, 9], 5: [1, 3, 5, 7, 9], 6: [1, 3, 4, 6, 7, 9] };
  const FACE: Record<number, [number, number]> = { 1: [0, 0], 6: [0, 180], 2: [0, -90], 5: [0, 90], 3: [-90, 0], 4: [90, 0] };
  const flat = $derived(ui.view !== '3d');
  let dice: HTMLDivElement[] = $state([]);
  // what the flat dice show right now (random faces while they shuffle, then the roll)
  let shown = $state<[number, number] | null>(null);

  // every time `rolling` changes, roll the dice and land on `roll`
  $effect(() => {
    void rolling;
    if (!roll) return;
    const target = roll;
    if (flat) {
      if (reducedMotion() || !rolling) {
        shown = [...target];
        return;
      }
      let ticks = 0;
      const timer = setInterval(() => {
        ticks += 1;
        if (ticks >= 8) {
          clearInterval(timer);
          shown = [...target];
          dice.forEach((el) => el?.animate(
            [{ transform: 'rotate(-12deg) scale(1.12)' }, { transform: 'rotate(0) scale(1)' }],
            { duration: 260, easing: 'cubic-bezier(.2,.7,.3,1)' }
          ));
          return;
        }
        shown = [1 + Math.floor(Math.random() * 6), 1 + Math.floor(Math.random() * 6)];
      }, 90);
      return () => clearInterval(timer);
    }
    target.forEach((value, k) => {
      const el = dice[k];
      if (!el) return;
      const [rx, ry] = FACE[value];
      const final = `rotateX(${rx - 20}deg) rotateY(${ry + 25}deg)`;
      if (reducedMotion() || !rolling) {
        el.style.transform = final;
        return;
      }
      const spinX = 720 + k * 360;
      const spinY = 720 - k * 360;
      el.animate(
        [
          { transform: 'rotateX(-20deg) rotateY(25deg) translateY(-60px)' },
          { transform: `rotateX(${rx + spinX / 2}deg) rotateY(${ry + spinY / 2}deg) translateY(8px)`, offset: 0.6 },
          { transform: `rotateX(${rx - 20 + spinX}deg) rotateY(${ry + 25 + spinY}deg)` }
        ],
        { duration: 1000, easing: 'cubic-bezier(.2,.7,.3,1)', fill: 'forwards' }
      );
    });
  });
</script>

{#if roll}
  <!-- the result is announced as text; the faces are decoration -->
  <div class="dice" class:flat role="img" aria-label="{roll[0]} + {roll[1]}">
    {#each [0, 1] as k (k)}
      {#if flat}
        {@const value = (shown ?? roll)[k]}
        <div class="die2d" bind:this={dice[k]} aria-hidden="true">
          {#each Array(9) as _, i (i)}{#if PIPS[value].includes(i + 1)}<i></i>{:else}<span></span>{/if}{/each}
        </div>
      {:else}
        <div class="die" bind:this={dice[k]} aria-hidden="true">
          {#each [1, 2, 3, 4, 5, 6] as n (n)}
            <div class="f f{n}">{#each Array(9) as _, i (i)}{#if PIPS[n].includes(i + 1)}<i></i>{:else}<span></span>{/if}{/each}</div>
          {/each}
        </div>
      {/if}
    {/each}
  </div>
{/if}

<style>
  .dice { display: flex; gap: 14px; perspective: 600px; justify-content: center; padding: 6px; }
  .dice.flat { perspective: none; gap: 10px; }
  .die { width: 36px; height: 36px; position: relative; transform-style: preserve-3d; transform: rotateX(-20deg) rotateY(25deg); }
  .f { position: absolute; inset: 0; background: var(--die-face); border: 1.5px solid var(--die-line); border-radius: 7px; display: grid; grid-template: repeat(3, 1fr) / repeat(3, 1fr); padding: 5px; backface-visibility: hidden; }
  .f i, .die2d i { width: 6px; height: 6px; border-radius: 50%; background: var(--die-pip); place-self: center; }
  .f1 { transform: translateZ(18px); } .f6 { transform: rotateY(180deg) translateZ(18px); }
  .f2 { transform: rotateY(90deg) translateZ(18px); } .f5 { transform: rotateY(-90deg) translateZ(18px); }
  .f3 { transform: rotateX(90deg) translateZ(18px); } .f4 { transform: rotateX(-90deg) translateZ(18px); }
  .die2d {
    width: 36px; height: 36px; box-sizing: border-box; background: var(--die-face); border: 1.5px solid var(--die-line);
    border-radius: 7px; display: grid; grid-template: repeat(3, 1fr) / repeat(3, 1fr); padding: 5px;
    box-shadow: 0 2px 0 var(--die-line);
  }
</style>
