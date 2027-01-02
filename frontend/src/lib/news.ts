/** The changes of a big version, by section (#### and lower stay inside): what comes before the first «###», and then each one with
 *  how many changes it holds, to fold them. */
/** the three headings of every version since v3.5, always in this order (CHANGELOG.md): each with its drawing */
export const KIND_ICON: Record<string, string> = { Nuevo: 'spark', Mejorado: 'better', Arreglado: 'mended' };

export type Section = { title: string; markdown: string; n: number };

export function sections(markdown: string): { intro: string; list: Section[] } {
  const [intro, ...rest] = `\n${markdown}`.split(/\n### /);
  return {
    intro: intro.trim(),
    list: rest.map((part) => {
      const [title, ...body] = part.split('\n');
      return { title: title.trim(), markdown: body.join('\n').trim(), n: body.filter((l) => /^[-*] /.test(l)).length };
    })
  };
}
