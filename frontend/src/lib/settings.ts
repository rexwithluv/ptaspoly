/* The sections of Ajustes and their addresses (#p-security). */
export const SECTIONS = ['appearance', 'play', 'notifications', 'security', 'invite', 'data'] as const;
export type SectionId = (typeof SECTIONS)[number];

/** what used to be a section of its own and is now a part of another: old links still land on it */
const PART_OF: Record<string, SectionId> = { language: 'appearance', theme: 'appearance', quiet: 'notifications', away: 'notifications' };

/** the section an address asks for; null if it asks for none (or for one that does not exist) */
export function sectionOf(hash: string): SectionId | null {
  const id = hash.replace(/^#p-/, '');
  if ((SECTIONS as readonly string[]).includes(id)) return id as SectionId;
  return Object.hasOwn(PART_OF, id) ? PART_OF[id] : null;
}
