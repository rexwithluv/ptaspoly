/** The icon a board square shows: its own `icon` from the board YAML, else one per square type. */
const DEFAULT_ICON: Record<string, string> = {
  go: 'go', jail: 'lamp', free: 'cunca', go_to_jail: 'taxi', chance: 'star', community: 'chest',
  tax: 'coins', transit: 'train', utility: 'bulb'
};
export function iconOf(square: { icon?: string | null; type: string }): string {
  return square.icon ?? DEFAULT_ICON[square.type] ?? 'go';
}

/** The back of a deck's cards: the icon of that deck's squares on this board (Becas in the USC, Suerte elsewhere). */
export function deckIcon(squares: { icon?: string | null; type: string }[], deck: string): string {
  return iconOf(squares.find((s) => s.type === deck) ?? { type: deck });
}
