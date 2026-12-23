import { describe, expect, it } from 'vitest';
import { DUCK_LEVEL, FADE_S, LOOKAHEAD_S, MusicEngine, STYLES, type TrackId } from './music-engine';

/*
 * A fake AudioContext: just enough WebAudio to run the engine, with a clock the test moves by hand.
 * It keeps every source (oscillator or noise) made, with when it starts and stops, to check that
 * notes fall on the beat and that nothing is left sounding.
 */
class Param {
  value: number;
  calls: [string, number, number][] = [];
  constructor(v = 0) { this.value = v; }
  setValueAtTime(v: number, t: number) { this.calls.push(['set', v, t]); return this; }
  linearRampToValueAtTime(v: number, t: number) { this.calls.push(['linear', v, t]); return this; }
  exponentialRampToValueAtTime(v: number, t: number) {
    if (v <= 0) throw new RangeError('exponential ramps need a positive value');
    this.calls.push(['exp', v, t]); return this;
  }
  setTargetAtTime(v: number, t: number) { this.calls.push(['target', v, t]); return this; }
  cancelScheduledValues(t: number) { this.calls.push(['cancel', 0, t]); return this; }
}
class Node {
  outs = new Set<unknown>();
  connect(n: unknown) { this.outs.add(n); return n; }
  disconnect() { this.outs.clear(); }
}
class Source extends Node {
  startAt: number | null = null;
  stopAt: number | null = null;
  stopCalls = 0;
  onended: (() => void) | null = null;
  ended = false;
  constructor(readonly kind: 'osc' | 'noise', readonly ctx: FakeContext) { super(); ctx.sources.push(this); }
  start(t = 0) { this.startAt = t; }
  stop(t = 0) {
    this.stopCalls++;
    this.stopAt = Math.max(t, this.ctx.currentTime);
  }
}
class Osc extends Source {
  type = 'sine';
  frequency = new Param(440);
  detune = new Param(0);
  constructor(ctx: FakeContext) { super('osc', ctx); }
}
class Buffer {
  data: Float32Array[];
  constructor(ch: number, readonly length: number) { this.data = Array.from({ length: ch }, () => new Float32Array(length)); }
  getChannelData(i: number) { return this.data[i]; }
}
class FakeContext {
  currentTime = 0;
  sampleRate = 200;
  state: 'running' | 'suspended' | 'closed' = 'running';
  destination = new Node();
  sources: Source[] = [];
  gains: (Node & { gain: Param })[] = [];
  filters: (Node & { type: string; frequency: Param; Q: Param })[] = [];
  createGain() { const g = Object.assign(new Node(), { gain: new Param(1) }); this.gains.push(g); return g; }
  createBiquadFilter() { const f = Object.assign(new Node(), { type: 'lowpass', frequency: new Param(350), Q: new Param(1) }); this.filters.push(f); return f; }
  createOscillator() { return new Osc(this); }
  createBufferSource() { return Object.assign(new Source('noise', this), { buffer: null as Buffer | null }); }
  createBuffer(ch: number, len: number) { return new Buffer(ch, len); }
  createConvolver() { return Object.assign(new Node(), { buffer: null as Buffer | null }); }
  createDynamicsCompressor() { return Object.assign(new Node(), { threshold: new Param(-24), ratio: new Param(12) }); }
  /** move the clock; sources whose stop time has passed end */
  advance(s: number) {
    this.currentTime += s;
    for (const src of this.sources) {
      if (!src.ended && src.stopAt !== null && src.stopAt <= this.currentTime) {
        src.ended = true;
        src.onended?.();
      }
    }
  }
  /** sources that would still sound after now */
  sounding() { return this.sources.filter((s) => !s.ended && (s.stopAt === null || s.stopAt > this.currentTime)); }
}

/** fake timers: the test runs the scheduler when it wants */
function timers() {
  const live = new Map<number, () => void>();
  let n = 0;
  return {
    live,
    setInterval: (fn: () => void) => { live.set(++n, fn); return n; },
    clearInterval: (id: unknown) => void live.delete(id as number),
    run: () => [...live.values()].forEach((fn) => fn())
  };
}

function setup(volume = 0.5) {
  const ctx = new FakeContext();
  const tm = timers();
  const engine = new MusicEngine(ctx as unknown as BaseAudioContext, volume, tm);
  /** let `seconds` go by, with the scheduler running every `every` seconds */
  const go = (seconds: number, every = 0.04) => {
    for (let t = 0; t < seconds - 1e-9; t += every) {
      ctx.advance(every);
      tm.run();
    }
  };
  return { ctx, tm, engine, go };
}

const starts = (ctx: FakeContext, kind: 'osc' | 'noise', from = 0) =>
  [...new Set(ctx.sources.filter((s) => s.kind === kind && s.startAt !== null && s.startAt >= from).map((s) => +s.startAt!.toFixed(9)))].sort((a, b) => a - b);

describe('the music scheduler', () => {
  it('puts every note on the beat of the audio clock, however the timer runs', () => {
    const { ctx, tm, engine } = setup();
    engine.play('tui');
    // a timer that comes at uneven moments (10 to 120 ms)
    let r = 1;
    for (let i = 0; i < 400; i++) {
      r = (r * 48271) % 2147483647;
      ctx.advance(0.01 + (r % 110) / 1000);
      tm.run();
    }
    const eighth = 60 / STYLES.tui.bpm / 2;
    const hats = starts(ctx, 'noise'); // «Ascensor» has a hat on every eighth
    expect(hats.length).toBeGreaterThan(50);
    hats.forEach((t, i) => expect(t).toBeCloseTo(0.1 + i * eighth, 6));
    // and nothing is scheduled further ahead than the look-ahead window
    const last = Math.max(...ctx.sources.map((s) => s.startAt ?? 0));
    expect(last).toBeLessThan(ctx.currentTime + LOOKAHEAD_S + 0.1);
  });

  it('a late timer skips what it missed instead of playing it all at once', () => {
    const { ctx, tm, engine, go } = setup();
    engine.play('tui');
    go(2);
    const before = ctx.sources.length;
    ctx.advance(3); // the page was busy for 3 s
    tm.run();
    const fresh = ctx.sources.slice(before);
    expect(fresh.every((s) => (s.startAt ?? 0) >= ctx.currentTime - 1e-9)).toBe(true);
    const eighth = 60 / STYLES.tui.bpm / 2;
    // only what fits in the look-ahead window: a beat or so, not 3 s of notes
    expect(starts(ctx, 'noise', ctx.currentTime).length).toBeLessThanOrEqual(Math.ceil(LOOKAHEAD_S / eighth) + 1);
    // and still on the same grid
    for (const t of starts(ctx, 'noise', ctx.currentTime)) expect(((t - 0.1) / eighth) % 1).toBeCloseTo(0, 5);
  });

  it('waits while the context sleeps', () => {
    const { ctx, tm, engine } = setup();
    ctx.state = 'suspended';
    engine.play('tui');
    tm.run();
    expect(ctx.sources.length).toBe(0);
    ctx.state = 'running';
    ctx.advance(0.05);
    tm.run();
    expect(ctx.sources.length).toBeGreaterThan(0);
  });

  it('plays a piece the same way every time (the demo\'s seed)', () => {
    const notes = (id: TrackId) => {
      const { ctx, engine, go } = setup();
      engine.play(id);
      go(8);
      return ctx.sources.filter((s): s is Osc => s instanceof Osc).map((o) => `${o.startAt?.toFixed(4)}:${o.frequency.value.toFixed(2)}`);
    };
    for (const id of ['night', 'usc'] as const) expect(notes(id)).toEqual(notes(id));
  });

  it('the organ has no drums, the auction its wooden clock', () => {
    const pray = setup();
    pray.engine.play('pray');
    pray.go(6);
    expect(pray.ctx.sources.some((s) => s.kind === 'noise')).toBe(false);
    const auction = setup();
    auction.engine.play('auction');
    auction.go(2);
    expect(auction.ctx.filters.some((f) => f.type === 'bandpass' && f.Q.value === 12)).toBe(true);
  });
});

describe('fades, and nothing left hanging', () => {
  it('a change of piece crossfades, then the old one lets go of all its notes', () => {
    const { ctx, engine, go } = setup();
    engine.play('tui');
    go(3);
    const old = ctx.sources.slice();
    engine.play('jail');
    expect(engine.track).toBe('jail');
    expect(engine.playerCount).toBe(2);
    go(0.5);
    // the old one is still there, fading out
    expect(engine.playerCount).toBe(2);
    go(FADE_S);
    expect(engine.playerCount).toBe(1);
    // nothing of the old piece sounds any more
    expect(old.filter((s) => !s.ended && (s.stopAt === null || s.stopAt > ctx.currentTime))).toEqual([]);
    // the fader of the new one goes from silence to full in FADE_S
    const fader = ctx.gains.filter((g) => g.gain.calls.some(([k, v]) => k === 'linear' && v === 1)).at(-1);
    expect(fader?.gain.calls.find(([k]) => k === 'linear')?.[2]).toBeCloseTo(3 + FADE_S, 1);
  });

  it('the same piece again does not restart it', () => {
    const { engine, go } = setup();
    engine.play('tui');
    go(1);
    engine.play('tui');
    expect(engine.playerCount).toBe(1);
  });

  it('fading out to silence stops every note and the timer', () => {
    const { ctx, tm, engine, go } = setup();
    engine.play('night');
    go(4);
    engine.play(null);
    expect(engine.track).toBeNull();
    go(FADE_S + 0.2);
    expect(engine.playerCount).toBe(0);
    expect(ctx.sounding()).toEqual([]);
    expect(engine.liveSources).toBe(0);
    expect(tm.live.size).toBe(0);
  });

  it('fadeAll says how long until silence (the page is hiding)', () => {
    const { engine, go } = setup();
    expect(engine.fadeAll()).toBe(0); // nothing playing
    engine.play('usc');
    go(1);
    expect(engine.fadeAll()).toBe(FADE_S * 1000);
  });

  it('close stops everything at once and disconnects', () => {
    const { ctx, tm, engine, go } = setup();
    engine.play('end');
    go(5);
    engine.play('auction');
    go(0.3);
    expect(ctx.sounding().length).toBeGreaterThan(0);
    engine.close();
    expect(ctx.sounding()).toEqual([]);
    expect(tm.live.size).toBe(0);
    expect(ctx.destination).toBeDefined();
    // and it no longer plays anything
    engine.play('tui');
    expect(engine.playerCount).toBe(0);
  });
});

describe('volume and ducking', () => {
  it('the volume goes from 0 to 60 % gain, like the demo', () => {
    const { ctx, engine } = setup(0.45);
    expect(ctx.gains[0].gain.value).toBeCloseTo(0.27, 5);
    engine.setVolume(2);
    expect(ctx.gains[0].gain.calls.at(-1)).toEqual(['target', 0.6, 0]);
    engine.setVolume(-1);
    expect(ctx.gains[0].gain.calls.at(-1)).toEqual(['target', 0, 0]);
  });

  it('steps back under a sound effect and comes back after it', () => {
    const { ctx, engine, go } = setup();
    engine.duck(1); // nothing playing: nothing to do
    const duck = ctx.gains[1].gain;
    expect(duck.calls).toEqual([]);
    engine.play('tui');
    go(1);
    engine.duck(0.75);
    engine.duck(0.2); // a shorter one in the middle does not cut the first short
    const targets = duck.calls.filter(([k]) => k === 'target');
    expect(targets.at(-2)?.[1]).toBe(DUCK_LEVEL);
    expect(targets.at(-1)?.[1]).toBe(1);
    expect(targets.at(-1)?.[2]).toBeCloseTo(ctx.currentTime + 0.75, 6);
  });
});
