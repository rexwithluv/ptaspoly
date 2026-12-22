<script lang="ts">
  import { reducedMotion } from '$lib/theme.svelte';

  /** The dice: two flat faces that shuffle for a moment and land on the roll. */
  let { roll, rolling = 0 }: { roll: [number, number] | null; rolling?: number } = $props();
  const PIPS: Record<number, number[]> = { 1: [5], 2: [1, 9], 3: [1, 5, 9], 4: [1, 3, 7, 9], 5: [1, 3, 5, 7, 9], 6: [1, 3, 4, 6, 7, 9] };
  let dice: HTMLDivElement[] = $state([]);
  // what the dice show right now (random faces while they shuffle, then the roll)
  let shown = $state<[number, number] | null>(null);

  // every time `rolling` changes, roll the dice and land on `roll`
  $effect(() => {
    void rolling;
    if (!roll) return;
    const target = roll;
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
  });
</script>

{#if roll}
  <!-- the result is announced as text; the faces are decoration -->
  <div class="dice" role="img" aria-label="{roll[0]} + {roll[1]}">
    {#each [0, 1] as k (k)}
      {@const value = (shown ?? roll)[k]}
      <div class="die" bind:this={dice[k]} aria-hidden="true">
        {#each Array(9) as _, i (i)}{#if PIPS[value].includes(i + 1)}<i></i>{:else}<span></span>{/if}{/each}
      </div>
    {/each}
  </div>
{/if}

<style>
  .dice { display: flex; gap: 10px; justify-content: center; padding: 6px; }
  .die {
    width: 36px; height: 36px; box-sizing: border-box; background: var(--die-face); border: 1.5px solid var(--die-line);
    border-radius: 7px; display: grid; grid-template: repeat(3, 1fr) / repeat(3, 1fr); padding: 5px;
    box-shadow: 0 2px 0 var(--die-line);
  }
  .die i { width: 6px; height: 6px; border-radius: 50%; background: var(--die-pip); place-self: center; }
</style>
