import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';

// What is a button looks like a button: a button never dresses as a link (the old `button.link`),
// and a red quiet button (`quiet danger`, for leaving, deleting or signing out) carries its
// warning icon (or a bin, to delete a message of the chat, where it can be alone), so it does not hang on the colour alone.
function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return files(path);
    return name.endsWith('.svelte') ? [path] : [];
  });
}

const root = join(__dirname, '..');
const sources = files(root).map((f) => [f.slice(root.length + 1), readFileSync(f, 'utf8')] as const);
const BUTTON = /<button\b(?:=>|[^>])*>[\s\S]*?<\/button>/g;
const classOf = (tag: string) => tag.match(/^<button\b(?:=>|[^>])*?\sclass="([^"]*)"/)?.[1].split(/\s+/) ?? [];

describe('buttons look like buttons', () => {
  it('no button is styled as a link', () => {
    const bad = sources.flatMap(([f, src]) => [...src.matchAll(BUTTON)].filter((m) => classOf(m[0]).includes('link')).map(() => f));
    expect(bad).toEqual([]);
  });
  it('a red quiet button has its icon', () => {
    const bad = sources.flatMap(([f, src]) =>
      [...src.matchAll(BUTTON)]
        .filter((m) => { const c = classOf(m[0]); return c.includes('quiet') && c.includes('danger'); })
        .filter((m) => !/<Icon name="(alert|bin)"/.test(m[0]))
        .map(() => f));
    expect(bad).toEqual([]);
  });
  it('there is no solid red button: next to the main one it could be told apart only by colour', () => {
    const bad = sources.flatMap(([f, src]) => [...src.matchAll(BUTTON)].filter((m) => { const c = classOf(m[0]); return c.includes('danger') && !c.includes('quiet'); }).map(() => f));
    expect(bad).toEqual([]);
  });
  it('there are red quiet buttons to check', () => {
    const n = sources.reduce((sum, [, src]) => sum + [...src.matchAll(BUTTON)].filter((m) => classOf(m[0]).includes('danger') && classOf(m[0]).includes('quiet')).length, 0);
    expect(n).toBeGreaterThanOrEqual(6);
  });
});
