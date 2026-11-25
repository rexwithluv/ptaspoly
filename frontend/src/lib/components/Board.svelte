<script lang="ts">
  import type { Snippet } from 'svelte';
  import { loc } from '$lib/i18n/index.svelte';
  import type { Board, GameState, Participant } from '$lib/types';
  import Piece from './Piece.svelte';

  let {
    board, state, participants, onselect, center
  }: {
    board: Board;
    state: GameState;
    participants: Participant[];
    onselect: (index: number) => void;
    center?: Snippet;
  } = $props();

  const SIDE = 10; // 40 squares → 11×11 grid

  /** Grid row/column (1-based) of square i, going anticlockwise from the bottom-right corner. */
  function cell(i: number): { row: number; col: number; side: 'bottom' | 'left' | 'top' | 'right' } {
    if (i <= SIDE) return { row: SIDE + 1, col: SIDE + 1 - i, side: 'bottom' };
    if (i <= 2 * SIDE) return { row: SIDE + 1 - (i - SIDE), col: 1, side: 'left' };
    if (i <= 3 * SIDE) return { row: 1, col: 1 + (i - 2 * SIDE), side: 'top' };
    return { row: 1 + (i - 3 * SIDE), col: SIDE + 1, side: 'right' };
  }

  const groupColor = (id?: string | null) => board.groups.find((g) => g.id === id)?.color;
  const byEngineId = $derived(new Map(participants.map((p) => [p.engine_id, p])));
  const icons: Record<string, string> = {
    go: '➜', jail: '🪩', free: '🍷', go_to_jail: '🚕', chance: '?', community: '🏛️', tax: '💶',
    transit: '🚆', utility: '💡'
  };
  const transitIcons: Record<string, string> = { t01: '🚆', t02: '🚌', t03: '⛴️', t04: '✈️' };
</script>

{#if board.squares.length === 4 * SIDE}
  <div class="board" role="grid" aria-label={loc(board.name)}>
    {#each board.squares as square, i (square.id)}
      {@const c = cell(i)}
      {@const prop = state.properties[square.id]}
      {@const owner = prop?.owner ? byEngineId.get(prop.owner) : null}
      {@const here = state.players.filter((p) => p.position === i && !p.bankrupt)}
      <button
        type="button"
        class="sq {c.side} {square.type}"
        class:corner={i % SIDE === 0}
        class:mortgaged={prop?.mortgaged}
        style="grid-row:{c.row};grid-column:{c.col};{owner ? `--owner:${owner.color}` : ''}"
        onclick={() => onselect(i)}
        aria-label={loc(square.name)}
      >
        {#if square.type === 'street'}
          <span class="band" style="background:{groupColor(square.group)}"></span>
        {:else}
          <span class="icon">{square.type === 'transit' ? (transitIcons[square.id] ?? '🚆') : icons[square.type]}</span>
        {/if}
        <span class="name">{loc(square.name)}</span>
        {#if prop?.level}
          <span class="level">{prop.level === 5 ? '🏢' : '🏠'.repeat(prop.level)}</span>
        {/if}
        {#if owner}<span class="owner" title={owner.name}></span>{/if}
        {#if here.length}
          <span class="tokens">
            {#each here as pl (pl.id)}
              {@const part = byEngineId.get(pl.id)}
              {#if part}<Piece piece={part.piece} color={part.color} size={14} title={part.name} />{/if}
            {/each}
          </span>
        {/if}
      </button>
    {/each}
    <div class="center">{@render center?.()}</div>
  </div>
{:else}
  <p class="muted">Board layout for {board.squares.length} squares is not supported yet.</p>
{/if}

<style>
  .board {
    display: grid;
    grid-template-columns: 1.45fr repeat(9, 1fr) 1.45fr;
    grid-template-rows: 1.45fr repeat(9, 1fr) 1.45fr;
    aspect-ratio: 1;
    width: 100%;
    max-width: min(100%, 720px);
    margin: 0 auto;
    gap: 1px;
    background: var(--granite-300);
    border: 2px solid var(--granite-500);
    border-radius: 12px;
    overflow: hidden;
    font-size: clamp(5px, 1.35vw, 9.5px);
  }
  .sq {
    all: unset;
    position: relative;
    background: var(--cream-light);
    color: var(--granite-900);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: flex-start;
    overflow: hidden;
    cursor: pointer;
    text-align: center;
    line-height: 1.05;
    min-width: 0;
  }
  .sq:focus-visible { outline: 2px solid var(--ria); z-index: 2; }
  .sq.left .band, .sq.right .band { position: absolute; top: 0; bottom: 0; width: 22%; height: auto; }
  .sq.left .band { right: 0; }
  .sq.right .band { left: 0; }
  .sq.top .band { position: absolute; bottom: 0; left: 0; right: 0; }
  .band { display: block; width: 100%; height: 22%; flex-shrink: 0; }
  .name { padding: 1px; font-weight: 700; word-break: break-word; hyphens: auto; display: -webkit-box; -webkit-line-clamp: 3; line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
  .icon { font-size: 1.6em; line-height: 1.2; }
  .corner { background: var(--cream); }
  .corner .icon { font-size: 2.8em; }
  .corner .name { font-size: 1.05em; }
  .level { font-size: 0.95em; letter-spacing: -2px; }
  .owner { position: absolute; inset: 0; border: 2.5px solid var(--owner); pointer-events: none; }
  .mortgaged { background: repeating-linear-gradient(45deg, var(--cream-light), var(--cream-light) 4px, var(--granite-100) 4px, var(--granite-100) 8px); }
  .tokens { position: absolute; bottom: 1px; left: 0; right: 0; display: flex; flex-wrap: wrap; justify-content: center; gap: 1px; }
  .center {
    grid-row: 2 / 11; grid-column: 2 / 11;
    background: var(--cream);
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    padding: 4%; font-size: 14px; text-align: center; gap: 8px; overflow: hidden;
  }
  @media (max-width: 520px) { .center { font-size: 12px; } }
</style>
