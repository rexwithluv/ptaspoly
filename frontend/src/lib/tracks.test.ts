import { expect, it } from 'vitest';
import { clock, titleOf } from './tracks';

it('a track is called like its file, and its length reads like a clock', () => {
  expect(titleOf('Noite_de_verán.mp3')).toBe('Noite de verán');
  expect(titleOf('01. Mr. X.m4a')).toBe('01. Mr. X');
  expect(titleOf('.mp3')).toBe('.mp3');
  expect(titleOf('a'.repeat(200) + '.mp3')).toHaveLength(80);
  expect([0, 9.9, 60, 192.4, 3600].map(clock)).toEqual(['0:00', '0:09', '1:00', '3:12', '60:00']);
});
