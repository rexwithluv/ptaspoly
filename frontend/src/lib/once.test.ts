import { describe, expect, it } from 'vitest';
import { MARK_MS, onceAcrossTabs, type OnceStore } from './once';

/** one localStorage shared by the tabs, a clock and a list of timers that the test runs by hand */
function world() {
  const data = new Map<string, string>();
  const store: OnceStore = { get: (k) => data.get(k) ?? null, set: (k, v) => void data.set(k, v), keys: () => [...data.keys()], remove: (k) => void data.delete(k) };
  let t = 1_000_000;
  const timers: { at: number; fn: () => void }[] = [];
  const tab = (focused: boolean) => {
    const heard: string[] = [];
    const notice = (key: string) =>
      onceAcrossTabs(key, () => heard.push(key), { focused, store, now: () => t, later: (fn, ms) => void timers.push({ at: t + ms, fn }), random: () => 0.5 });
    return { heard, notice };
  };
  const advance = (ms: number) => {
    t += ms;
    for (const tm of timers.splice(0).sort((a, b) => a.at - b.at)) (tm.at <= t ? tm.fn : () => timers.push(tm))();
  };
  return { tab, advance, data };
}

describe('onceAcrossTabs', () => {
  it('the tab in front says it at once, the one behind stays quiet', () => {
    const w = world();
    const front = w.tab(true), back = w.tab(false);
    back.notice('turn:g:7');
    front.notice('turn:g:7');
    expect(front.heard).toEqual(['turn:g:7']);
    w.advance(2000);
    expect(back.heard).toEqual([]);
  });

  it('with no tab in front, the first one to wake up says it and the other stays quiet', () => {
    const w = world();
    const a = w.tab(false), b = w.tab(false);
    a.notice('turn:g:8');
    w.advance(100);
    b.notice('turn:g:8');
    w.advance(2000);
    expect(a.heard.length + b.heard.length).toBe(1);
    expect(a.heard).toEqual(['turn:g:8']);
  });

  it('a single tab behind the others (or alone, without focus) still says it', () => {
    const w = world();
    const only = w.tab(false);
    only.notice('turn:g:9');
    expect(only.heard).toEqual([]);
    w.advance(1000);
    expect(only.heard).toEqual(['turn:g:9']);
  });

  it('each thing is said once, and different things are said each', () => {
    const w = world();
    const front = w.tab(true);
    front.notice('turn:g:10');
    front.notice('turn:g:10');
    front.notice('turn:g:11');
    expect(front.heard).toEqual(['turn:g:10', 'turn:g:11']);
  });

  it('a mark older than a minute no longer counts, and old marks are cleared', () => {
    const w = world();
    const front = w.tab(true);
    front.notice('turn:g:12');
    w.advance(MARK_MS + 1);
    front.notice('turn:g:12');
    expect(front.heard).toEqual(['turn:g:12', 'turn:g:12']);
    front.notice('turn:g:13');
    expect([...w.data.keys()].sort()).toEqual(['ptaspoly.sound.turn:g:12', 'ptaspoly.sound.turn:g:13']);
  });

  it('without storage it still says it', () => {
    const heard: string[] = [];
    onceAcrossTabs('x', () => heard.push('x'), { focused: true, store: null });
    expect(heard).toEqual(['x']);
  });
});
