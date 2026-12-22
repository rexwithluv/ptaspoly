/*
 * Player colours (issue #75): Okabe–Ito, made to be told apart with any colour vision, with
 * graphite instead of pure black. Same list as PLAYER_PALETTE in backend services/colors.py
 * (a backend test checks they match). In a game, a colour too much like someone else's is
 * swapped for one of these.
 */
export const PLAYER_PALETTE = [
  '#0072b2', '#d55e00', '#009e73', '#e69f00', '#cc79a7', '#56b4e9', '#f0e442', '#3d3d3d',
  // v2.11.0: red, navy, purple, sand, dark green and mint, as far from the rest as these are
  '#c8102e', '#1f3a6e', '#8a2be2', '#c9b27c', '#2f6b2a', '#b8f0d8',
] as const;
