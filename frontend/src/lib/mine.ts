/*
 * «Lo mío» (#151): what one player has of each colour group, for the row under the board.
 * Pure: the board and the game state in, one entry per group in which they own a street.
 */
import type { Board, GameState, Group } from './types';

export type GroupTally = {
  group: Group;
  /** the group's streets in board order: yours or not, and mortgaged */
  streets: { id: string; mine: boolean; mortgaged: boolean }[];
  have: number;
  total: number;
  complete: boolean;
  mortgaged: number;
};

/** The colour groups in which `player` (an engine id) owns at least one street, in board order. */
export function groupTally(board: Board, state: GameState, player: string | null): GroupTally[] {
  if (!player) return [];
  const out: GroupTally[] = [];
  for (const group of board.groups) {
    const streets = board.squares
      .filter((s) => s.type === 'street' && s.group === group.id)
      .map((s) => {
        const p = state.properties[s.id];
        const mine = p?.owner === player;
        return { id: s.id, mine, mortgaged: mine && !!p?.mortgaged };
      });
    const have = streets.filter((s) => s.mine).length;
    if (!have) continue;
    out.push({
      group, streets, have, total: streets.length, complete: have === streets.length,
      mortgaged: streets.filter((s) => s.mortgaged).length
    });
  }
  return out;
}
