import { describe, expect, it } from 'vitest';
import { SECTIONS, sectionOf } from './settings';

describe('sectionOf', () => {
  it('finds each section by its address', () => {
    for (const id of SECTIONS) expect(sectionOf(`#p-${id}`)).toBe(id);
  });
  it('old links land on the section that now holds that part', () => {
    expect(sectionOf('#p-language')).toBe('appearance');
    expect(sectionOf('#p-quiet')).toBe('notifications');
    expect(sectionOf('#p-away')).toBe('notifications');
  });
  it('anything else is the index', () => {
    for (const hash of ['', '#', '#p-nothing', '#p-toString']) expect(sectionOf(hash)).toBeNull();
  });
});
