import { setBoardVoice } from './i18n/index.svelte';
import type { Board } from './types';

/** On the page of a game or of a board: its words (#109) and its colours (themes/boards.css), until you leave. */
export function dressPage(board: Pick<Board, 'id' | 'voice'> | null | undefined): () => void {
  setBoardVoice(board?.voice);
  if (board) document.documentElement.dataset.board = board.id;
  return () => {
    setBoardVoice(null);
    delete document.documentElement.dataset.board;
  };
}
