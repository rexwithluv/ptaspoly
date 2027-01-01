import { boardVoice, setBoardVoice } from './i18n/index.svelte';
import { wearBoardLook } from './theme.svelte';
import type { Board } from './types';

/** The boards whose games colour the whole page, on top of your theme (themes/boards.css). */
const BOARD_LOOK: Record<string, string> = { boyberry: 'boyberry' };

/**
 * On the page of a game or of a board: its words (#109) and the colours of its streets, until you
 * leave. With an open game (`playing`), also the colours of the whole page, if it has them; yours come back on leaving.
 */
export function dressPage(board: Pick<Board, 'id' | 'voice' | 'jail'> | null | undefined, playing = false): () => void {
  setBoardVoice(boardVoice(board));
  if (board) document.documentElement.dataset.board = board.id;
  if (playing) wearBoardLook((board && BOARD_LOOK[board.id]) ?? null);
  return () => {
    setBoardVoice(null);
    delete document.documentElement.dataset.board;
    wearBoardLook(null);
  };
}
