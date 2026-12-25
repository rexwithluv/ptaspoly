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

/** What stands on a street after four casiñas, drawn: a church, unless the board's voice says something else. */
const TOP_BUILDING: Record<string, string> = { usc: 'hotel', boyberry: 'gloryhole' };
export function topBuildingIcon(voice: string | null | undefined): string {
  return TOP_BUILDING[voice?.split('+')[0] ?? ''] ?? 'church';
}

/** What you pick one of three of in «Noche de farolas»: a streetlight, or a door downstairs in the BoyBerry. */
export function lampIcon(voice: string | null | undefined): string {
  return voice?.split('+')[0] === 'boyberry' ? 'gloryhole' : 'lamp';
}
