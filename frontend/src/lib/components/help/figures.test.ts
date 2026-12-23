import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { FIGURES, sections } from './figures';

const manual = (l: string) => readFileSync(join(__dirname, `../../../../../config/help/${l}/rules.md`), 'utf8');

describe('drawings of the manual', () => {
  it.each(['es', 'gl'])('every drawing of the %s manual exists, and every drawing is used', (l) => {
    const text = manual(l);
    const placed = sections(text).flatMap((s) => (s.figure ? [s.figure.name] : []));
    expect([...placed].sort()).toEqual(Object.keys(FIGURES).sort());
    expect(text.match(/!\[/g)).toHaveLength(placed.length); // none left as an ordinary image
  });

  it('takes the drawing out of its section and keeps the rest', () => {
    const [intro, turn, end] = sections('# A\n\nhi\n## Turn\n![four steps](fig:turno)\n\ntext\n## End\nbye');
    expect(intro).toEqual({ heading: '', body: '# A\n\nhi\n' });
    expect(turn).toEqual({ heading: '## Turn\n', body: '\ntext\n', figure: { name: 'turno', alt: 'four steps' } });
    expect(end).toEqual({ heading: '## End\n', body: 'bye' });
  });
});
