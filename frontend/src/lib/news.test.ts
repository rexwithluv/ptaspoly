import { describe, expect, it } from 'vitest';
import { sections } from './news';

describe('the changes of a big version, folded by section', () => {
  it('splits by «###» and counts the changes, not what hangs from them', () => {
    const r = sections('Hola.\n\n### El BoyBerry\n- Uno.\n  - Detalle.\n- Dos.\n\n### Arreglado\n- **Tres.** Y ya.\n');
    expect(r.intro).toBe('Hola.');
    expect(r.list.map((s) => [s.title, s.n])).toEqual([['El BoyBerry', 2], ['Arreglado', 1]]);
    expect(r.list[0].markdown).toBe('- Uno.\n  - Detalle.\n- Dos.');
  });
  it('without sections, everything is the introduction', () => {
    expect(sections('- Uno.')).toEqual({ intro: '- Uno.', list: [] });
    expect(sections('### Solo\n- Uno.').intro).toBe('');
  });
});
