import { describe, expect, it } from 'vitest';
import { insertMention, mentionCandidates, mentionQuery, splitMentions } from './mentions';
import type { Participant } from './types';

const who = (id: number, name: string, username: string | null, is_me = false) =>
  ({ id, name, username, is_me }) as Participant;
const ANA = who(1, 'Ana', 'ana', true);
const BEA = who(2, 'Bea Martínez', 'bea');
const CRIS = who(3, 'Cris', 'cris_2');
const GONE = who(4, 'Cuenta borrada', null);
const PEOPLE = [ANA, BEA, CRIS, GONE];

describe('reading mentions in a message', () => {
  it('cuts out the @nicks of people of the game, whatever the case', () => {
    expect(splitMentions('hola @bea, ¿y @CRIS_2?', PEOPLE)).toEqual([
      { text: 'hola ' }, { nick: 'bea', who: BEA }, { text: ', ¿y ' }, { nick: 'CRIS_2', who: CRIS }, { text: '?' }
    ]);
    expect(splitMentions('@ana', PEOPLE)).toEqual([{ nick: 'ana', who: ANA }]);
  });
  it('leaves everything else as text: unknown nicks, addresses, nicks glued to more letters', () => {
    for (const text of ['@dora ven', 'ana@bea.com', '@@bea', 'x@bea', '@bear', '@be', 'sin nada'])
      expect(splitMentions(text, PEOPLE), text).toEqual([{ text }]);
  });
  it('never turns text into markup', () => {
    const parts = splitMentions('<b>@bea</b>', PEOPLE);
    expect(parts).toEqual([{ text: '<b>' }, { nick: 'bea', who: BEA }, { text: '</b>' }]);
  });
});

describe('writing a mention', () => {
  it('finds the @ being written before the caret', () => {
    expect(mentionQuery('hola @be', 8)).toEqual({ start: 5, query: 'be' });
    expect(mentionQuery('@', 1)).toEqual({ start: 0, query: '' });
    expect(mentionQuery('hola @bea y', 11)).toBeNull();
    expect(mentionQuery('ana@ex', 6)).toBeNull();
    expect(mentionQuery('hola @be más', 8)).toEqual({ start: 5, query: 'be' });
  });
  it('offers the people of the game but you, by nick or by a word of the name', () => {
    expect(mentionCandidates(PEOPLE, '')).toEqual([BEA, CRIS]);
    expect(mentionCandidates(PEOPLE, 'cr')).toEqual([CRIS]);
    expect(mentionCandidates(PEOPLE, 'mart')).toEqual([BEA]);
    expect(mentionCandidates(PEOPLE, 'Martí')).toEqual([BEA]);
    expect(mentionCandidates(PEOPLE, 'an')).toEqual([]);
    expect(mentionCandidates(PEOPLE, 'zz')).toEqual([]);
  });
  it('puts "@nick " in place of what was typed, and the caret after it', () => {
    expect(insertMention('hola @be', 5, 8, 'bea')).toEqual({ text: 'hola @bea ', caret: 10 });
    expect(insertMention('@b y más', 0, 2, 'bea')).toEqual({ text: '@bea y más', caret: 5 });
    expect(insertMention('@bxx', 0, 2, 'bea')).toEqual({ text: '@bea ', caret: 5 });
  });
});
