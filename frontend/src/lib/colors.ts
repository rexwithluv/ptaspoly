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

/**
 * The same colours as they are shown to choose from: warm to cool, then the neutrals, each with
 * the key of its name. Games still hand them out in PLAYER_PALETTE order.
 */
export const PALETTE_SHOWN = [
  { color: '#c8102e', name: 'color.red' },
  { color: '#d55e00', name: 'color.orange' },
  { color: '#e69f00', name: 'color.amber' },
  { color: '#f0e442', name: 'color.yellow' },
  { color: '#b8f0d8', name: 'color.mint' },
  { color: '#009e73', name: 'color.green' },
  { color: '#2f6b2a', name: 'color.dark_green' },
  { color: '#56b4e9', name: 'color.sky' },
  { color: '#0072b2', name: 'color.blue' },
  { color: '#1f3a6e', name: 'color.navy' },
  { color: '#8a2be2', name: 'color.purple' },
  { color: '#cc79a7', name: 'color.pink' },
  { color: '#c9b27c', name: 'color.sand' },
  { color: '#3d3d3d', name: 'color.graphite' },
] as const;
