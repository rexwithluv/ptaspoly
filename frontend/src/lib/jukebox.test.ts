import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { Jukebox, Shuffle, STALL_MS } from './jukebox';

describe('the round', () => {
  it('plays every song once before repeating, and never one twice in a row', () => {
    for (let n = 2; n <= 6; n++) {
      const songs = Array.from({ length: n }, (_, i) => i + 1);
      const order = new Shuffle(songs);
      const heard = [order.current!];
      while (heard.length < n * 30) heard.push(order.next()!);
      for (let i = 0; i < heard.length; i += n) expect([...heard.slice(i, i + n)].sort()).toEqual(songs);
      heard.forEach((s, i) => i && expect(s).not.toBe(heard[i - 1]));
    }
  });

  it('starts anywhere: it is not always the same one', () => {
    expect(new Set(Array.from({ length: 200 }, () => new Shuffle([1, 2, 3]).current)).size).toBe(3);
  });

  it('one alone goes round; a broken one leaves; without any there is nothing', () => {
    const one = new Shuffle([5]);
    expect([one.current, one.next(), one.next()]).toEqual([5, 5, 5]);
    expect(one.drop()).toBeNull();
    const two = new Shuffle([1, 2]);
    const broken = two.current;
    const other = two.drop();
    expect(other).not.toBe(broken);
    expect([two.next(), two.next()]).toEqual([other, other]);
    expect(new Shuffle([]).current).toBeNull();
  });
});

class FakeAudio {
  src = '';
  preload = '';
  duration = NaN;
  currentTime = 0;
  paused = true;
  refuse = false;
  private on = new Map<string, { fn: () => void; once: boolean }[]>();
  addEventListener(k: string, fn: () => void, o?: { once?: boolean }) { this.on.set(k, [...(this.on.get(k) ?? []), { fn, once: !!o?.once }]); }
  emit(k: string) {
    const all = this.on.get(k) ?? [];
    this.on.set(k, all.filter((x) => !x.once));
    all.forEach((x) => x.fn());
  }
  play() {
    if (this.refuse) return Promise.reject(Object.assign(new Error(), { name: 'NotAllowedError' }));
    this.paused = false;
    return Promise.resolve();
  }
  pause() { this.paused = true; }
  removeAttribute() { this.src = ''; }
  load() {}
}
const node = () => ({
  gain: { value: 0, ramps: [] as [number, number][], setValueAtTime(v: number) { this.value = v; }, cancelScheduledValues() {}, setTargetAtTime(v: number) { this.value = v; },
    linearRampToValueAtTime(v: number, at: number) { this.value = v; this.ramps.push([v, at]); } },
  connect() {}, disconnect() {}
});

function make(songs = [1, 2]) {
  const el = new FakeAudio();
  const gains: ReturnType<typeof node>[] = [];
  const ctx = { currentTime: 0, destination: {}, createMediaElementSource: node, createGain: () => { const g = node(); gains.push(g); return g; } };
  const order = new Shuffle(songs);
  const stuck = vi.fn();
  const box = new Jukebox(ctx as unknown as AudioContext, 0.5, { audio: () => el as unknown as HTMLAudioElement, url: (s) => `/${s}` }, stuck);
  return { el, order, box, stuck, fader: gains[0].gain };
}

describe('the player', () => {
  beforeEach(() => void vi.useFakeTimers());
  afterEach(() => void vi.useRealTimers());

  it('fades in, fades out near the end and goes on with the next one', () => {
    const { el, order, box, fader } = make();
    box.play(order);
    const first = order.current;
    expect(el.src).toBe(`/${first}`);
    expect(fader.ramps.at(-1)![0]).toBe(1);
    el.emit('playing');
    el.duration = 100;
    el.currentTime = 50;
    el.emit('timeupdate');
    expect(fader.ramps.at(-1)![0]).toBe(1);
    el.currentTime = 99;
    el.emit('timeupdate');
    el.emit('timeupdate');
    expect(fader.ramps.at(-1)).toEqual([0, 1]);
    expect(fader.ramps).toHaveLength(2);
    el.emit('ended');
    expect(el.src).not.toBe(`/${first}`);
    expect(fader.ramps.at(-1)![0]).toBe(1);
  });

  it('skips a song that fails or does not arrive, and says when none is left', () => {
    const { el, order, box, stuck } = make([1, 2, 3]);
    box.play(order);
    el.emit('error');
    expect(stuck).not.toHaveBeenCalled();
    vi.advanceTimersByTime(STALL_MS + 10);
    expect(stuck).not.toHaveBeenCalled();
    el.emit('error');
    expect(stuck).toHaveBeenCalledExactlyOnceWith('broken');
  });

  it('asks for a tap, and starts on it', async () => {
    const { el, order, box, stuck } = make();
    el.refuse = true;
    box.play(order);
    await vi.advanceTimersByTimeAsync(0);
    expect(stuck).toHaveBeenCalledExactlyOnceWith('tap');
    el.refuse = false;
    box.play(order);
    expect(el.paused).toBe(false);
    await vi.advanceTimersByTimeAsync(STALL_MS - 100);
    expect(stuck).toHaveBeenCalledOnce();
  });

  it('pausing fades first, and coming back before that never cuts it', () => {
    const { el, order, box } = make();
    box.play(order);
    el.emit('playing');
    box.play(null);
    expect(el.paused).toBe(false);
    box.play(order);
    vi.advanceTimersByTime(5000);
    expect(el.paused).toBe(false);
    box.play(null);
    vi.advanceTimersByTime(5000);
    expect(el.paused).toBe(true);
  });

  it('another context goes on from the same second', () => {
    const { el, order, box } = make();
    box.play(order);
    el.emit('playing');
    el.currentTime = 42;
    expect(box.fadeAll()).toBe(1500);
    el.currentTime = 43;
    el.emit('ended'); // too late: the round is no longer this player's
    vi.advanceTimersByTime(1500);
    box.close();
    const again = new FakeAudio();
    const ctx = { currentTime: 0, destination: {}, createMediaElementSource: node, createGain: node };
    new Jukebox(ctx as unknown as AudioContext, 0.5, { audio: () => again as unknown as HTMLAudioElement, url: (s) => `/${s}` }, () => {}).play(order);
    again.emit('loadedmetadata');
    expect(again.currentTime).toBe(42);
    expect(again.src).toBe(`/${order.current}`);
  });

  it('another moment: this song fades out, the other sounds, and back it goes on where it was', () => {
    const { el, order: game, box, fader } = make([1, 2]);
    const auction = new Shuffle([9]);
    box.play(game);
    el.emit('playing');
    const song = game.current;
    el.currentTime = 30;
    box.play(auction);
    expect(fader.ramps.at(-1)![0]).toBe(0);
    expect(el.src).toBe(`/${song}`); // still fading
    el.currentTime = 31.5;
    vi.advanceTimersByTime(1500);
    expect([el.src, el.paused, game.at]).toEqual(['/9', false, 31.5]);
    el.currentTime = 0;
    el.emit('playing');
    el.currentTime = 12;
    box.play(game);
    vi.advanceTimersByTime(1500);
    el.currentTime = 0;
    el.emit('loadedmetadata');
    expect([el.src, el.currentTime, game.current]).toEqual([`/${song}`, 31.5, song]);
    expect([auction.current, auction.at]).toEqual([9, 12]);
  });

  it('a moment that passes before the fade ends does not change the song', () => {
    const { el, order, box, fader } = make([1]);
    box.play(order);
    el.emit('playing');
    box.play(new Shuffle([9]));
    box.play(null);
    box.play(order);
    vi.advanceTimersByTime(5000);
    expect([el.src, el.paused, fader.ramps.at(-1)![0]]).toEqual(['/1', false, 1]);
  });

  it('a song that ends or stalls on its way out leaves its round in order', () => {
    const { el, order, box, stuck } = make([1, 2]);
    box.play(order);
    el.emit('playing');
    const first = order.current;
    el.currentTime = 99;
    box.play(null);
    el.emit('waiting');
    el.emit('ended');
    vi.advanceTimersByTime(STALL_MS * 2);
    expect(order.current).not.toBe(first);
    expect([order.at, el.paused, stuck.mock.calls.length]).toEqual([0, true, 0]);
  });

  it('a tap makes it ready without sounding, and never touches what is on', () => {
    const { el, order, box } = make();
    const play = vi.spyOn(el, 'play');
    box.ready();
    expect([play.mock.calls.length, el.paused, el.src]).toEqual([1, true, '']);
    box.play(order);
    box.ready();
    expect([play.mock.calls.length, el.paused]).toEqual([2, false]);
  });
});
