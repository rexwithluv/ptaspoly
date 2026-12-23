import type { Board, GroupBuild } from './types';

type Text = { key: string; params: Record<string, unknown> };

/** Whether this step raises every street of the group (they were even) or only the ones behind. */
export const wholeGroup = (board: Board, group: string, squares: string[]) =>
  squares.length === board.squares.filter((s) => s.type === 'street' && s.group === group).length;

/** What the button does, with its total: a house (or a church) in each street, or levelling them. */
export function groupBuildLabel(board: Board, group: string, step: GroupBuild): Text {
  const key = !wholeGroup(board, group, step.squares) ? 'act.group_level' : step.level === 5 ? 'act.group_hotel' : 'act.group_build';
  return { key, params: { n: step.cost } };
}

/** Why it cannot be done now, or null. */
export function groupBuildWhy(step: GroupBuild): Text | null {
  if (step.blocked) return { key: `act.group.${step.blocked}`, params: {} };
  return step.missing ? { key: 'act.group_missing', params: { n: step.missing, count: step.squares.length, level: step.level } } : null;
}
