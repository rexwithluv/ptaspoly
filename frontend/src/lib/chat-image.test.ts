import { describe, expect, it } from 'vitest';
import { ATTEMPTS, fitWithin, imageFromClipboard, looksLikeImage, MAX_BYTES, MAX_SIDE } from './chat-image';

const file = (type: string) => ({ kind: 'file', type, getAsFile: () => ({ type, name: 'x' }) as File });
const str = (type: string) => ({ kind: 'string', type, getAsFile: () => null });

describe('chat images (#253): shrinking', () => {
  it('keeps the longest side within 1600 px and the shape', () => {
    expect(fitWithin(4032, 3024)).toEqual({ width: 1600, height: 1200 });
    expect(fitWithin(1080, 2400)).toEqual({ width: 720, height: 1600 });
    expect(fitWithin(5000, 10)).toEqual({ width: 1600, height: 3 });
  });
  it('never makes a picture bigger, nor empty', () => {
    expect(fitWithin(640, 480)).toEqual({ width: 640, height: 480 });
    expect(fitWithin(20000, 1)).toEqual({ width: 1600, height: 1 });
    expect(fitWithin(0, 300)).toEqual({ width: 0, height: 0 });
  });
  it('tries smaller and smaller, starting at the full size, under the server limit', () => {
    expect(ATTEMPTS[0].side).toBe(MAX_SIDE);
    expect(ATTEMPTS.map((a) => a.side)).toEqual([...ATTEMPTS.map((a) => a.side)].sort((a, b) => b - a));
    expect(ATTEMPTS.every((a) => a.quality > 0.5 && a.quality < 0.9)).toBe(true);
    expect(MAX_BYTES).toBe(2 * 1024 * 1024);
  });
});

describe('chat images (#253): pasting', () => {
  it('takes the pasted picture', () => {
    expect(imageFromClipboard([file('image/png')])?.type).toBe('image/png');
    // copying an image in a browser also brings its HTML
    expect(imageFromClipboard([str('text/html'), file('image/png')])?.type).toBe('image/png');
  });
  it('lets text be pasted as usual, even when a picture comes with it (cells of a spreadsheet)', () => {
    expect(imageFromClipboard([str('text/plain')])).toBeNull();
    expect(imageFromClipboard([str('text/plain'), file('image/png')])).toBeNull();
    expect(imageFromClipboard([file('application/pdf')])).toBeNull();
    expect(imageFromClipboard(null)).toBeNull();
  });
  it('recognises pictures, also from a phone that does not say the type', () => {
    expect(looksLikeImage({ type: 'image/heic' })).toBe(true);
    expect(looksLikeImage({ type: '', name: 'IMG_0001.HEIC' })).toBe(true);
    expect(looksLikeImage({ type: 'application/pdf', name: 'a.pdf' })).toBe(false);
    expect(looksLikeImage({ type: '', name: 'notas.txt' })).toBe(false);
  });
});
