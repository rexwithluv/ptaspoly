import { boardVoice, setBoardVoice } from './i18n/index.svelte';
import { wearBoardSkin } from './theme.svelte';
import type { Board } from './types';

/** The boards whose games dress the whole page, whatever your theme is (themes/boards.css). */
const BOARD_SKIN: Record<string, string> = { boyberry: 'boyberry' };

/**
 * On the page of a game or of a board: its words (#109) and the colours of its streets, until you
 * leave. With an open game (`playing`), also its whole look, if it has one; yours comes back on leaving.
 */
export function dressPage(board: Pick<Board, 'id' | 'voice' | 'jail'> | null | undefined, playing = false): () => void {
  setBoardVoice(boardVoice(board));
  if (board) document.documentElement.dataset.board = board.id;
  if (playing) wearBoardSkin((board && BOARD_SKIN[board.id]) ?? null);
  return () => {
    setBoardVoice(null);
    delete document.documentElement.dataset.board;
    wearBoardSkin(null);
  };
}
