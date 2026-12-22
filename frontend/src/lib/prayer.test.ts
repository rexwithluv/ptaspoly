import { describe, expect, it } from 'vitest';
import { deeds, optionOrder, timeLeft } from './prayer';

const QUESTIONS = ['purse', 'wallet', 'bus_seat', 'exam', 'change', 'kitten', 'lost_child', 'neighbour', 'tip', 'car_scratch', 'blood', 'lottery'];

describe('«Perdón divino»', () => {
  it('the good option is not always first, and each situation keeps its order', () => {
    const firsts = QUESTIONS.map((q) => optionOrder(q)[0]);
    expect(firsts).toContain('good');
    expect(firsts).toContain('bad');
    for (const q of QUESTIONS) expect(optionOrder(q)).toEqual(optionOrder(q));
  });
  it('what someone did reads as one phrase, in the second person for the reader', () => {
    expect(deeds(['purse', 'wallet', 'blood'], ['good', 'bad', 'good'], false))
      .toBe('le devolvió el bolso a una señora, se quedó el dinero de una cartera perdida y donó sangre');
    expect(deeds(['blood'], ['bad'], true)).toBe('te comiste el bocadillo de los donantes sin donar');
  });
  it('the countdown, until it is time', () => {
    const now = Date.parse('2026-12-22T10:00:00Z');
    expect(timeLeft('2026-12-22T10:09:41Z', now)).toBe('9:41');
    expect(timeLeft('2026-12-22T11:00:05Z', now)).toBe('1:00:05');
    expect(timeLeft('2026-12-22T09:59:00Z', now)).toBeNull();
    expect(timeLeft(null, now)).toBeNull();
  });
});
