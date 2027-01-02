import { expect, it } from 'vitest';
import { clock, dropped, isTrackName, titleOf } from './tracks';

it('a track is called like its file, and its length reads like a clock', () => {
  expect(titleOf('Noite_de_verán.mp3')).toBe('Noite de verán');
  expect(titleOf('01. Mr. X.m4a')).toBe('01. Mr. X');
  expect(titleOf('.mp3')).toBe('.mp3');
  expect(titleOf('a'.repeat(200) + '.mp3')).toHaveLength(80);
  expect([0, 9.9, 60, 192.4, 3600].map(clock)).toEqual(['0:00', '0:09', '1:00', '3:12', '60:00']);
});

it('only what could be a track is sent, whatever its case', () => {
  expect(['a.mp3', 'B.M4A', 'foto.jpg', 'mp3', 'a.mp3.zip'].map(isTrackName)).toEqual([true, true, false, false, false]);
});

it('of what is dropped, the folders go apart from the files', () => {
  const entry = (name: string, isDirectory: boolean) => ({ kind: 'file', webkitGetAsEntry: () => ({ name, isDirectory }) });
  const song = new File(['x'], 'a.mp3', { type: 'audio/mpeg' }), folder = new File([], 'Discos');
  const from = { items: [entry('a.mp3', false), entry('Discos', true), { kind: 'string' }], files: [song, folder] } as unknown as DataTransfer;
  expect(dropped(from)).toEqual([[song], ['Discos']]);
});
