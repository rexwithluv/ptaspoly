/*
 * Background music, synthesised with WebAudio (no audio files): «Ascensor» and its family, one
 * piece per board and per moment of the game, and one for the menus (see soundtrack.ts for which one plays when).
 *
 * This file only makes sound on the AudioContext it is given, so the tests can drive it with a
 * fake one. Who gives it the context, and when, is music.ts.
 *
 * - Every piece is an endless bossa loop of 8 bars of 8 eighths, scheduled a little ahead on the
 *   audio clock (never on the timer's clock), so it does not drift however late the timer runs.
 * - A change of piece is a crossfade (FADE_S); a piece that has faded out stops every note it
 *   still had sounding and lets go of its nodes: nothing is left hanging.
 */

export type TrackId = 'menu' | 'tui' | 'usc' | 'jail' | 'night' | 'pray' | 'auction' | 'end' | 'perreo' | 'funk' | 'after';

/** a bar: the bass root and the chord on top (MIDI notes) */
type Chord = [number, number[]];

export type Style = {
  bpm: number;
  ch: Chord[];
  /** electric piano, vibraphone or chapel organ */
  keys: 'ep' | 'vib' | 'organ';
  /** -1 nothing (organ), 0 no drums and a bare comping, 1 hats, 2 hats and brushes */
  drums: -1 | 0 | 1 | 2;
  mel: number[] | null;
  lead?: 'sax';
  /** a wooden tick tock (auctions) */
  tick?: boolean;
  /** a disco downstairs: a bass drum on every beat, the bass off the beat and in octaves */
  disco?: boolean;
  groove?: Groove;
  /** a flourish at the end of every round of the loop (end of game) */
  bright?: boolean;
  /** low-pass on the whole piece: 700 Hz is «heard through the wall» */
  cut: number;
  /** extra room on top of the common reverb (the night) */
  echo?: number;
};

// «Ascensor»: the chords of the approved demo, in major and its minor sister
const MAJ: Chord[] = [[53, [57, 60, 64, 67]], [52, [55, 59, 62, 67]], [50, [53, 57, 60, 64]], [43, [53, 57, 59, 64]], [48, [52, 55, 59, 62]], [45, [55, 60, 64, 67]], [50, [53, 57, 60, 65]], [43, [53, 56, 59, 65]]];
const MIN: Chord[] = [[45, [55, 60, 64, 67]], [50, [53, 57, 60, 65]], [52, [56, 59, 62, 65]], [45, [55, 60, 64, 67]], [41, [57, 60, 64, 67]], [50, [53, 57, 60, 65]], [52, [56, 59, 62, 64]], [52, [56, 59, 62, 65]]];
const up = (ch: Chord[], n: number): Chord[] => ch.map(([r, c]) => [r + n, c.map((m) => m + n)]);
const PENT = [60, 62, 64, 67, 69, 72, 74, 76];
const MPENT = [57, 60, 62, 64, 67, 69, 72, 74];

/** [sixteenth, note, length in sixteenths, note it slides from] */
type N = [number, number, number, number?];
type Vow = 'a' | 'o' | 'u' | 'e' | 'i';
type Groove = {
  swing: number;
  /** 16 sixteenths a bar: x hit, o soft hit */
  kick: string; snare?: string; clap?: string; hat?: string; open?: string; cow?: string; fill?: string;
  /** one per bar (8): root */
  roots: number[];
  bass: 'sub' | 'finger' | 'acid';
  /** semitones over the root, by bar in turn */
  line: N[][];
  chords?: number[][]; stab?: string; stabVoice?: 'wah' | 'saw';
  /** melody by bar of the 16-bar round */
  lead?: Record<number, N[]>; leadVoice?: 'sax' | 'pluck' | 'talk';
  talk?: Record<number, [number, number, number, Vow, Vow][]>;
};
const PERREO: Groove = {
  swing: 0, kick: 'x---x---x---x---', snare: '---x--x----x--x-', hat: 'o-o-o-o-o-o-o-o-', open: '--------------o-', cow: '',
  fill: '---x--x---xxx-xx',
  roots: [33, 29, 36, 31, 33, 29, 26, 28], bass: 'sub',
  line: [[[0, 0, 3], [3, 0, 3], [6, 12, 2, 0], [8, 0, 3], [11, 0, 3], [14, 7, 2]], [[0, 0, 3], [3, 0, 3], [6, 7, 2], [8, 0, 3], [11, 12, 2, 0], [14, 0, 2]]],
  chords: [[57, 60, 64], [57, 60, 65], [55, 60, 64], [55, 59, 62], [57, 60, 64], [57, 60, 65], [57, 62, 65], [56, 59, 64]], stab: '---x--x----x--x-', stabVoice: 'saw',
  leadVoice: 'pluck',
  lead: Object.fromEntries([0, 2, 4, 6, 8, 10, 12, 14].flatMap((b) => [
    [b, [[0, 76, 1], [2, 76, 1], [3, 81, 2], [6, 79, 1], [8, 76, 2], [11, 74, 1], [12, 76, 1], [14, 72, 2]] as N[]],
    [b + 1, (b % 4 ? [[0, 74, 1], [3, 72, 1], [6, 71, 2], [8, 68, 2], [11, 71, 1], [14, 74, 2]] : [[0, 72, 1], [3, 72, 1], [6, 69, 2], [11, 69, 1], [12, 72, 1], [14, 74, 2]]) as N[]]])),
  talk: { 1: [[8, 69, 3, 'u', 'a'], [12, 64, 3, 'a', 'o']], 3: [[4, 72, 2, 'e', 'e'], [7, 72, 2, 'e', 'e'], [10, 69, 5, 'u', 'a']], 5: [[8, 69, 3, 'u', 'a'], [12, 64, 3, 'a', 'o']], 7: [[0, 71, 2, 'a', 'a'], [3, 71, 2, 'a', 'a'], [6, 68, 8, 'a', 'u']],
    9: [[8, 69, 3, 'u', 'a'], [12, 64, 3, 'a', 'o']], 11: [[4, 72, 2, 'e', 'e'], [7, 72, 2, 'e', 'e'], [10, 69, 5, 'u', 'a']], 13: [[8, 69, 3, 'u', 'a'], [12, 64, 3, 'a', 'o']], 15: [[0, 71, 2, 'a', 'a'], [3, 71, 2, 'a', 'a'], [6, 76, 8, 'a', 'u']] }
};
const FUNK: Groove = {
  swing: 0.16, kick: 'x--x--x---x-----', snare: '----x--o-o--x---', hat: 'x-xox-x-x-xox---', open: '--------------x-', fill: '----x--o-xx-xxxx',
  roots: [28, 28, 33, 33, 28, 28, 36, 35], bass: 'finger',
  line: [[[0, 0, 2], [3, 0, 1], [4, 12, 1], [6, 10, 1], [7, 12, 2], [10, 0, 1], [11, 3, 1, 2], [12, 5, 1], [14, 6, 1], [15, 7, 1]], [[0, 0, 3], [4, 12, 1], [7, 10, 1], [8, 7, 1], [10, 5, 1], [11, 3, 2], [14, -2, 1], [15, -1, 1]]],
  chords: [[62, 67, 71], [62, 67, 71], [61, 67, 71], [61, 67, 71], [62, 67, 71], [62, 67, 71], [64, 67, 70], [63, 69, 74]], stab: 'x-oxo-x-o-xox-xo', stabVoice: 'wah',
  leadVoice: 'sax',
  lead: Object.fromEntries([0, 8].flatMap((b) => [
    [b, [[2, 71, 2, 69], [4, 74, 3, 72], [8, 76, 7, 73]] as N[]], [b + 1, [[4, 79, 2, 76], [6, 76, 2], [8, 74, 2], [10, 71, 5, 73]] as N[]],
    [b + 3, [[0, 76, 2, 73], [3, 76, 1], [4, 79, 2], [6, 82, 2, 79], [8, 81, 3], [11, 79, 1], [12, 76, 4, 78]] as N[]],
    [b + 5, [[0, 83, 6, 79], [7, 81, 1], [8, 79, 2], [10, 76, 6, 78]] as N[]], [b + 7, [[0, 78, 2, 75], [2, 81, 2], [4, 83, 2], [6, 87, 9, 81]] as N[]]])),
  talk: { 2: [[4, 64, 3, 'u', 'a'], [12, 64, 3, 'u', 'a']], 6: [[0, 64, 6, 'o', 'a'], [8, 67, 6, 'u', 'a']], 10: [[4, 64, 3, 'u', 'a'], [12, 67, 3, 'u', 'a']], 14: [[0, 64, 6, 'o', 'a'], [8, 70, 7, 'u', 'a']] }
};
const AFTER: Groove = {
  swing: 0.06, kick: 'x---x---x---x---', clap: '----x-------x---', hat: 'o-oxo-oxo-oxo-ox', open: '--x---x---x---x-', cow: '', fill: '----x--x-x--xxxx',
  roots: [33, 33, 33, 33, 29, 29, 28, 28], bass: 'acid',
  line: [[[0, 0, 1], [2, 0, 1], [3, 12, 1], [5, 0, 1], [6, 3, 2, 0], [8, 0, 1], [10, 12, 1, 7], [11, 0, 1], [13, 10, 1], [14, 12, 2, 10]], [[0, 0, 1], [2, 0, 1], [3, 12, 1], [5, 0, 1], [6, 7, 2, 3], [9, 0, 1], [10, 0, 1], [11, 15, 2, 12], [14, 3, 2, 5]]],
  chords: [[57, 60, 64, 67], [57, 60, 64, 67], [57, 60, 64, 67], [57, 60, 64, 67], [57, 60, 64, 65], [57, 60, 64, 65], [56, 59, 62, 64], [56, 59, 62, 65]], stab: '---x--x---x-----', stabVoice: 'saw',
  leadVoice: 'talk', lead: {},
  talk: Object.fromEntries([0, 8].flatMap((b) => [[b, [[0, 69, 2, 'u', 'a'], [3, 69, 2, 'u', 'a'], [6, 72, 3, 'u', 'a'], [10, 69, 2, 'a', 'o'], [12, 67, 3, 'o', 'u']]], [b + 1, [[2, 69, 2, 'u', 'a'], [6, 64, 2, 'e', 'i'], [10, 67, 5, 'o', 'a']]],
    [b + 2, [[0, 69, 2, 'u', 'a'], [3, 69, 2, 'u', 'a'], [6, 72, 3, 'u', 'a'], [10, 74, 2, 'a', 'o'], [12, 76, 4, 'o', 'a']]], [b + 4, [[0, 69, 2, 'u', 'a'], [3, 69, 2, 'u', 'a'], [6, 72, 3, 'u', 'a'], [10, 69, 2, 'a', 'o'], [12, 65, 3, 'o', 'u']]],
    [b + 6, [[0, 71, 2, 'e', 'a'], [4, 71, 2, 'e', 'a'], [8, 74, 2, 'e', 'a'], [12, 76, 3, 'i', 'a']]], [b + 7, [[0, 80, 10, 'u', 'a']]]]))
};

export const STYLES: Record<TrackId, Style> = {
  // outside the games (home, menus, lobby): the same tune, slower and higher, on a vibraphone and
  // with only the hats behind, so it can stay on without tiring
  menu: { bpm: 84, ch: up(MAJ, 3), keys: 'vib', drums: 1, mel: PENT.map((m) => m + 3), cut: 6000 },
  // Diócesis Tui-Vigo: «Ascensor» as it was approved
  tui: { bpm: 100, ch: MAJ, keys: 'ep', drums: 2, mel: PENT, cut: 20000 },
  // Campus USC: livelier, a tone lower, vibraphone instead of electric piano
  usc: { bpm: 108, ch: up(MAJ, -2), keys: 'vib', drums: 2, mel: PENT.map((m) => m - 2), cut: 20000 },
  // in Cruising: minor, slow, only bass and piano, through the wall
  jail: { bpm: 80, ch: MIN, keys: 'ep', drums: 0, mel: null, cut: 700 },
  // «Noche de farolas»: night bossa in minor, a soft sax on the melody, more room
  night: { bpm: 88, ch: MIN, keys: 'ep', drums: 1, mel: MPENT, lead: 'sax', cut: 20000, echo: 0.12 },
  // «Perdón divino»: the same chords on a chapel organ, no drums
  pray: { bpm: 60, ch: MAJ, keys: 'organ', drums: -1, mel: null, cut: 20000 },
  // an auction open: in a hurry, with a wooden clock
  auction: { bpm: 124, ch: MAJ, keys: 'ep', drums: 2, mel: PENT, tick: true, cut: 20000 },
  // the end of the game: a tone higher, brighter, with a flourish
  end: { bpm: 104, ch: up(MAJ, 2), keys: 'ep', drums: 2, mel: PENT.map((m) => m + 2), bright: true, cut: 20000 },
  perreo: { bpm: 97, ch: MIN, keys: 'ep', drums: 1, mel: null, cut: 20000, groove: PERREO },
  funk: { bpm: 106, ch: MIN, keys: 'ep', drums: 1, mel: null, cut: 20000, groove: FUNK },
  after: { bpm: 127, ch: MIN, keys: 'ep', drums: 1, mel: null, cut: 20000, groove: AFTER }
};

/** crossfade between pieces, and fade in and out (seconds) */
export const FADE_S = 1.5;
/** how far ahead notes are scheduled (s) and how often the scheduler looks (ms) */
export const LOOKAHEAD_S = 0.15;
export const TICK_MS = 40;
/** the music under a sound effect: this share of its volume */
export const DUCK_LEVEL = 0.35;
/** the volume control (0..1) is this much gain at the top */
const MAX_GAIN = 0.6;

const mtof = (m: number) => 440 * Math.pow(2, (m - 69) / 12);
const SILENT = 0.0001;

type Timers = {
  setInterval: (fn: () => void, ms: number) => unknown;
  clearInterval: (id: unknown) => void;
};
const realTimers: Timers = {
  setInterval: (fn, ms) => setInterval(fn, ms),
  clearInterval: (id) => clearInterval(id as ReturnType<typeof setInterval>)
};

/** one piece playing (or fading out) on the engine */
class Player {
  readonly style: Style;
  /** every voice of the piece goes here; then its filter, its own room and its fader */
  readonly bus: GainNode;
  private readonly filt: BiquadFilterNode;
  readonly fader: GainNode;
  private readonly room: ConvolverNode | null = null;
  private readonly roomSend: GainNode | null = null;
  /** the sources still sounding or waiting to sound, to stop them all when the piece goes */
  readonly live = new Set<AudioScheduledSourceNode>();
  nextTime: number;
  step = 0;
  private seed = 7;
  /** faded out: silent from this time on (audio clock), then disposed */
  endsAt: number | null = null;
  disposed = false;

  constructor(private readonly engine: MusicEngine, readonly id: TrackId, at: number) {
    const c = engine.ctx;
    this.style = STYLES[id];
    this.bus = c.createGain();
    this.filt = c.createBiquadFilter();
    this.filt.type = 'lowpass';
    this.filt.frequency.value = this.style.cut;
    this.fader = c.createGain();
    this.bus.connect(this.filt);
    this.filt.connect(this.fader);
    this.fader.connect(engine.input);
    if (this.style.echo) {
      // more room: a second send through the same hall, only for this piece
      this.roomSend = c.createGain();
      this.roomSend.gain.value = this.style.echo;
      this.room = c.createConvolver();
      this.room.buffer = engine.hall;
      this.fader.connect(this.roomSend);
      this.roomSend.connect(this.room);
      this.room.connect(engine.input);
    }
    this.fader.gain.setValueAtTime(0, at);
    this.fader.gain.linearRampToValueAtTime(1, at + FADE_S);
    this.nextTime = at + 0.1;
  }

  /** the demo's own little generator, so each piece always plays the same way */
  rnd() {
    this.seed = (this.seed * 16807) % 2147483647;
    return (this.seed - 1) / 2147483646;
  }

  /** seconds per eighth */
  get eighth() {
    return 60 / this.style.bpm / 2;
  }

  fadeOut(now: number) {
    if (this.endsAt !== null) return;
    const g = this.fader.gain;
    g.cancelScheduledValues(now);
    g.setValueAtTime(g.value, now);
    g.linearRampToValueAtTime(0, now + FADE_S);
    this.endsAt = now + FADE_S;
  }

  /** schedule what falls inside the look-ahead window */
  schedule(now: number) {
    const s = this.eighth;
    // the timer came late (a busy page, a sleeping context): skip what was missed, keeping the beat
    if (this.nextTime < now) {
      const missed = Math.ceil((now - this.nextTime) / s);
      this.nextTime += missed * s;
      this.step += missed;
    }
    while (this.nextTime < now + LOOKAHEAD_S && (this.endsAt === null || this.nextTime < this.endsAt)) {
      this.play(this.step, this.nextTime, s);
      this.nextTime += s;
      this.step++;
    }
  }

  /** stop whatever still sounds and let go of the nodes */
  dispose() {
    if (this.disposed) return;
    this.disposed = true;
    for (const src of this.live) {
      try {
        src.stop();
      } catch {
        /* already stopped */
      }
    }
    this.live.clear();
    for (const n of [this.bus, this.filt, this.fader, this.roomSend, this.room]) n?.disconnect();
  }

  // ------------------------------------------------------------------ voices (as in the demo)

  private src<T extends AudioScheduledSourceNode>(node: T, start: number, stop: number): T {
    node.start(start);
    node.stop(stop);
    this.live.add(node);
    node.onended = () => this.live.delete(node);
    return node;
  }

  private env(g: GainNode, t: number, a: number, peak: number, d: number, sus = SILENT) {
    g.gain.setValueAtTime(SILENT, t);
    g.gain.exponentialRampToValueAtTime(peak, t + a);
    g.gain.exponentialRampToValueAtTime(Math.max(sus, SILENT), t + a + d);
  }

  private partials(m: number, list: [number, number][], g: GainNode, t: number, stop: number) {
    const c = this.engine.ctx;
    for (const [r, a] of list) {
      const o = c.createOscillator();
      const og = c.createGain();
      o.type = 'sine';
      o.frequency.value = mtof(m) * r;
      og.gain.value = a;
      o.connect(og);
      og.connect(g);
      this.src(o, t, stop);
    }
  }

  private epiano(m: number, t: number, dur: number, v = 0.12) {
    const c = this.engine.ctx;
    const g = c.createGain();
    const f = c.createBiquadFilter();
    f.type = 'lowpass';
    f.frequency.value = 2600;
    this.partials(m, [[1, 1], [2.001, 0.35], [3.99, 0.08]], g, t, t + dur + 1.2);
    this.env(g, t, 0.006, v, dur + 0.9);
    g.connect(f);
    f.connect(this.bus);
  }

  private bass(m: number, t: number, dur: number, v = 0.22) {
    const c = this.engine.ctx;
    const o = c.createOscillator();
    const g = c.createGain();
    const f = c.createBiquadFilter();
    o.type = 'triangle';
    o.frequency.value = mtof(m);
    f.type = 'lowpass';
    f.frequency.value = 700;
    this.env(g, t, 0.01, v, dur * 0.9);
    o.connect(f);
    f.connect(g);
    g.connect(this.bus);
    this.src(o, t, t + dur + 0.2);
  }

  private noise() {
    const s = this.engine.ctx.createBufferSource();
    s.buffer = this.engine.noise;
    return s;
  }

  private hat(t: number, v = 0.03, dec = 0.05, freq = 8000) {
    const c = this.engine.ctx;
    const s = this.noise();
    const f = c.createBiquadFilter();
    const g = c.createGain();
    f.type = 'highpass';
    f.frequency.value = freq;
    this.env(g, t, 0.002, v, dec);
    s.connect(f);
    f.connect(g);
    g.connect(this.bus);
    this.src(s, t, t + dec + 0.05);
  }

  private organ(m: number, t: number, dur: number, v = 0.035) {
    const g = this.engine.ctx.createGain();
    this.partials(m, [[1, 1], [2, 0.6], [3, 0.3], [4, 0.25], [6, 0.1]], g, t, t + dur + 0.6);
    g.gain.setValueAtTime(SILENT, t);
    g.gain.exponentialRampToValueAtTime(v, t + 0.25);
    g.gain.setValueAtTime(v, t + dur - 0.1);
    g.gain.exponentialRampToValueAtTime(SILENT, t + dur + 0.5);
    g.connect(this.bus);
  }

  private vibes(m: number, t: number, dur: number, v = 0.09) {
    const c = this.engine.ctx;
    const g = c.createGain();
    const trem = c.createOscillator();
    const tg = c.createGain();
    trem.frequency.value = 5;
    tg.gain.value = 0.35;
    trem.connect(tg);
    const amp = c.createGain();
    amp.gain.value = 0.65;
    tg.connect(amp.gain);
    this.partials(m, [[1, 1], [4, 0.12], [10, 0.03]], g, t, t + dur + 1.6);
    this.src(trem, t, t + dur + 1.6);
    this.env(g, t, 0.004, v, dur + 1.3);
    g.connect(amp);
    amp.connect(this.bus);
  }

  private sax(m: number, t: number, dur: number, v = 0.05) {
    const c = this.engine.ctx;
    const o = c.createOscillator();
    const g = c.createGain();
    const f = c.createBiquadFilter();
    const f2 = c.createBiquadFilter();
    const lfo = c.createOscillator();
    const lg = c.createGain();
    o.type = 'sawtooth';
    o.frequency.value = mtof(m);
    lfo.frequency.value = 4.8;
    lg.gain.value = mtof(m) * 0.008;
    lfo.connect(lg);
    lg.connect(o.frequency);
    f.type = 'bandpass';
    f.frequency.value = mtof(m) * 2.2;
    f.Q.value = 1.4;
    f2.type = 'lowpass';
    f2.frequency.value = 2200;
    g.gain.setValueAtTime(SILENT, t);
    g.gain.exponentialRampToValueAtTime(v, t + 0.08);
    g.gain.setValueAtTime(v * 0.8, t + dur * 0.8);
    g.gain.exponentialRampToValueAtTime(SILENT, t + dur);
    o.connect(f);
    f.connect(f2);
    f2.connect(g);
    g.connect(this.bus);
    this.src(o, t, t + dur + 0.05);
    this.src(lfo, t, t + dur + 0.05);
  }

  private kick(t: number, v = 0.5) {
    const c = this.engine.ctx;
    const o = c.createOscillator();
    const g = c.createGain();
    o.type = 'sine';
    o.frequency.setValueAtTime(125, t);
    o.frequency.exponentialRampToValueAtTime(46, t + 0.09);
    this.env(g, t, 0.004, v, 0.24);
    o.connect(g);
    g.connect(this.bus);
    this.src(o, t, t + 0.32);
  }

  private wood(t: number, v = 0.08, freq = 1800) {
    const c = this.engine.ctx;
    const s = this.noise();
    const f = c.createBiquadFilter();
    const g = c.createGain();
    f.type = 'bandpass';
    f.frequency.value = freq;
    f.Q.value = 12;
    this.env(g, t, 0.001, v, 0.04);
    s.connect(f);
    f.connect(g);
    g.connect(this.bus);
    this.src(s, t, t + 0.08);
  }

  private osc(type: OscillatorType, m: number, t: number, stop: number, from?: number, detune = 0) {
    const o = this.engine.ctx.createOscillator();
    o.type = type; o.detune.value = detune;
    if (from === undefined) o.frequency.value = mtof(m);
    else { o.frequency.setValueAtTime(mtof(from), t); o.frequency.exponentialRampToValueAtTime(mtof(m), t + 0.07); }
    return this.src(o, t, stop);
  }
  private filt2(type: BiquadFilterType, freq: number, q: number) { const f = this.engine.ctx.createBiquadFilter(); f.type = type; f.frequency.value = freq; f.Q.value = q; return f; }
  private gain(v = 0) { const g = this.engine.ctx.createGain(); g.gain.value = v; return g; }
  private hold(g: GainNode, t: number, a: number, v: number, dur: number, rel: number) {
    g.gain.setValueAtTime(SILENT, t); g.gain.exponentialRampToValueAtTime(v, t + a); g.gain.setValueAtTime(v, t + Math.max(a, dur)); g.gain.exponentialRampToValueAtTime(SILENT, t + Math.max(a, dur) + rel);
  }
  private snare(t: number, v: number) {
    const g = this.gain(); this.env(g, t, 0.001, v * 0.7, 0.09);
    const o = this.osc('triangle', 54, t, t + 0.12); o.connect(g); g.connect(this.bus); this.hat(t, v, 0.13, 1700);
  }
  private clap(t: number, v: number) { for (const d of [0, 0.011, 0.023]) this.hat(t + d, v * 0.7, 0.03, 1100); this.hat(t + 0.03, v, 0.16, 1300); }
  private sub(m: number, t: number, dur: number, from?: number, v = 0.42) {
    const g = this.gain(), h = this.gain(0.16), f = this.filt2('lowpass', 520, 2);
    this.osc('sine', m, t, t + dur + 0.1, from).connect(g); this.osc('sawtooth', m, t, t + dur + 0.1, from).connect(h); h.connect(f); f.connect(g);
    this.hold(g, t, 0.008, v, dur, 0.06); g.connect(this.bus);
  }
  private finger(m: number, t: number, dur: number, from?: number, v = 0.36) {
    const g = this.gain(), f = this.filt2('lowpass', 300, 5);
    f.frequency.setValueAtTime(1700, t); f.frequency.exponentialRampToValueAtTime(330, t + 0.13);
    this.osc('sawtooth', m, t, t + dur + 0.1, from).connect(f); this.osc('sine', m, t, t + dur + 0.1, from).connect(g); f.connect(g);
    this.hold(g, t, 0.005, v, dur * 0.8, 0.05); g.connect(this.bus);
  }
  private acid(m: number, t: number, dur: number, open: number, from?: number, v = 0.2) {
    const g = this.gain(), f = this.filt2('lowpass', 300, 13), top = 500 + open * 2300;
    f.frequency.setValueAtTime(top, t); f.frequency.exponentialRampToValueAtTime(220 + open * 300, t + 0.16);
    this.osc('sawtooth', m + 12, t, t + dur + 0.1, from === undefined ? undefined : from + 12).connect(f); f.connect(g);
    const l = this.gain(1.1); this.osc('sine', m, t, t + dur + 0.1, from).connect(l); l.connect(g);
    this.hold(g, t, 0.004, v, dur * 0.85, 0.04); g.connect(this.bus);
  }
  /** the wah-wah guitar of a certain kind of film: it opens on one stroke and shuts on the next */
  private wah(ch: number[], t: number, dur: number, open: boolean, v = 0.11) {
    const g = this.gain(), f = this.filt2('bandpass', 700, 4);
    f.frequency.setValueAtTime(open ? 480 : 2300, t); f.frequency.exponentialRampToValueAtTime(open ? 2500 : 520, t + dur * 0.9 + 0.03);
    ch.forEach((m, j) => this.osc('sawtooth', m, t + j * 0.004, t + dur + 0.1, undefined, j * 4 - 4).connect(f));
    f.connect(g); this.hold(g, t + 0.012, 0.004, v, dur * 0.55, 0.05); g.gain.setValueAtTime(SILENT, t); g.connect(this.bus); this.hat(t, v * 0.12, 0.02, 3000);
  }
  private stab(ch: number[], t: number, dur: number, v = 0.045) {
    const g = this.gain(), f = this.filt2('lowpass', 1500, 3);
    f.frequency.setValueAtTime(3000, t); f.frequency.exponentialRampToValueAtTime(600, t + 0.18);
    ch.forEach((m) => { this.osc('sawtooth', m, t, t + dur + 0.2, undefined, -9).connect(f); this.osc('sawtooth', m, t, t + dur + 0.2, undefined, 9).connect(f); });
    f.connect(g); this.env(g, t, 0.004, v, dur + 0.08); g.connect(this.bus);
  }
  private pluck(m: number, t: number, dur: number, v = 0.075) {
    const g = this.gain(), f = this.filt2('lowpass', 2000, 4);
    f.frequency.setValueAtTime(4200, t); f.frequency.exponentialRampToValueAtTime(800, t + 0.16);
    this.osc('square', m, t, t + dur + 0.3).connect(f); this.osc('sawtooth', m, t, t + dur + 0.3, undefined, 8).connect(f);
    f.connect(g); this.env(g, t, 0.004, v, dur + 0.14); g.connect(this.bus);
  }
  /** a sax that slides up to the note and growls a little */
  private growl(m: number, t: number, dur: number, from?: number, v = 0.13) {
    const g = this.gain(), f = this.filt2('lowpass', 2600, 1), h = this.filt2('peaking', 1100, 1.2), vib = this.osc('sine', 0, t, t + dur + 0.15), vg = this.gain(0);
    h.gain.value = 9; vib.frequency.value = 5.6; vg.gain.setValueAtTime(0, t); vg.gain.linearRampToValueAtTime(mtof(m) * 0.014, t + Math.min(0.35, dur)); vib.connect(vg);
    const am = this.gain(0.8), r = this.osc('sine', 0, t, t + dur + 0.15), rg = this.gain(0.2); r.frequency.value = 31; r.connect(rg); rg.connect(am.gain);
    for (const [ty, d] of [['sawtooth', 0], ['square', 6]] as const) { const o = this.osc(ty, m, t, t + dur + 0.15, from, d); vg.connect(o.frequency); o.connect(h); }
    h.connect(f); f.connect(am); am.connect(g); this.hold(g, t, 0.03, v * 0.5, dur * 0.92, 0.07); g.connect(this.bus);
  }
  /** a talk box: a saw through the mouth, from one vowel to another («uah») */
  private talk(m: number, t: number, dur: number, a: Vow, b: Vow, v = 0.3) {
    const F: Record<Vow, number[]> = { a: [800, 1200, 2800], o: [450, 820, 2700], u: [325, 680, 2500], e: [430, 1850, 2600], i: [300, 2250, 3000] };
    const g = this.gain(), o = this.osc('sawtooth', m, t, t + dur + 0.12, m - 3), o2 = this.osc('sawtooth', m - 12, t, t + dur + 0.12, m - 15, 7);
    [1, 0.65, 0.3].forEach((w, j) => { const f = this.filt2('bandpass', F[a][j], 8), x = this.gain(w * 2.4); f.frequency.setValueAtTime(F[a][j], t); f.frequency.exponentialRampToValueAtTime(F[b][j], t + Math.min(dur * 0.7, 0.2)); o.connect(f); o2.connect(f); f.connect(x); x.connect(g); });
    this.hold(g, t, 0.02, v, dur * 0.85, 0.06); g.connect(this.bus);
  }
  private groove(gr: Groove, i: number, t0: number, x: number) {
    const bar = Math.floor(i / 8), b8 = bar % 8, b16 = bar % 16, root = gr.roots[b8], last = b8 === 7;
    for (const h of [0, 1]) {
      const n = (i % 8) * 2 + h, t = t0 + h * x * (1 + gr.swing), on = (p?: string) => (p?.[n] === 'x' ? 1 : p?.[n] === 'o' ? 0.4 : 0);
      const brk = last && n >= 8 && gr.bass !== 'finger';
      if (on(gr.kick) && !brk) this.kick(t, 0.62);
      const sn = last && gr.fill ? gr.fill : gr.snare; if (on(sn)) this.snare(t, 0.17 * on(sn));
      if (on(gr.clap)) this.clap(t, 0.13);
      if (on(gr.hat)) this.hat(t, 0.05 * on(gr.hat), 0.035, 8500);
      if (on(gr.open)) this.hat(t, 0.045, 0.17, 7000);
      for (const [k, semi, len, from] of gr.line[bar % gr.line.length]) if (k === n && !brk) {
        const f = from === undefined ? undefined : root + from, d = len * x;
        if (gr.bass === 'sub') this.sub(root + semi, t, d * 0.92, f); else if (gr.bass === 'finger') this.finger(root + semi, t, d, f); else this.acid(root + semi, t, d, 0.25 + 0.75 * (0.5 - 0.5 * Math.cos((bar * 16 + n) / 128 * 2 * Math.PI)), f);
      }
      const st = on(gr.stab); if (st && gr.chords) gr.stabVoice === 'wah' ? this.wah(gr.chords[b8], t, x * (st === 1 ? 1.3 : 0.6), n % 4 === 0 || n === 6, 0.17 * (st === 1 ? 1 : 0.6)) : this.stab(gr.chords[b8], t, x * 1.1);
      for (const [k, m, len, from] of gr.lead?.[b16] ?? []) if (k === n) gr.leadVoice === 'sax' ? this.growl(m - 12, t, len * x, from === undefined ? undefined : from - 12) : this.pluck(m, t, len * x);
      for (const [k, m, len, a, b] of gr.talk?.[b16] ?? []) if (k === n) this.talk(m - 5 * 0, t, len * x, a, b, gr.bass === 'acid' ? 0.26 : 0.2);
    }
  }

  /** eighth number i of the loop, at time t (s = seconds per eighth): the demo's `play` */
  private play(i: number, t: number, s: number) {
    const st = this.style;
    const bar = Math.floor(i / 8) % 8;
    const k = i % 8;
    const [root, ch] = st.ch[bar];
    if (st.groove) return this.groove(st.groove, i, t, s / 2);
    if (st.keys === 'organ') {
      if (k === 0) {
        ch.forEach((m) => this.organ(m, t, s * 8));
        this.organ(root, t, s * 8, 0.03);
      }
      return;
    }
    if (k === 0 || k === 4) this.bass(root, t, s * 1.4, st.drums === 0 ? 0.18 : 0.22);
    if ((k === 3 || k === 7) && st.drums !== 0) this.bass(root + 7, t, s * 0.9, 0.16);
    const hits = st.drums === 0 ? [0] : [0, 3, 6];
    if (hits.includes(k) || (k === 5 && this.rnd() < 0.3)) {
      ch.forEach((m, j) =>
        st.keys === 'vib'
          ? this.vibes(m, t + j * 0.01, s * 1.6, 0.04)
          : this.epiano(m, t + j * 0.008, s * (k === 0 ? 2.5 : 1.2), st.drums === 0 ? 0.04 : 0.05)
      );
    }
    if (st.drums >= 1) {
      this.hat(t, k % 2 ? 0.015 : 0.026, 0.06);
      if (st.drums === 2 && (k === 2 || k === 6)) this.hat(t, 0.02, 0.12, 2500);
    }
    if (st.tick && k % 2 === 0) this.wood(t, k === 0 ? 0.09 : 0.05, k === 0 ? 1500 : 2100);
    if (st.lead === 'sax') {
      if (k % 2 === 0 && this.rnd() < (bar % 2 ? 0.7 : 0.35)) {
        const note = st.mel![Math.floor(this.rnd() * st.mel!.length)] + 12;
        this.sax(note, t, s * (1.5 + Math.floor(this.rnd() * 3)));
      }
    } else if (st.mel && bar % 2 === 1 && k % 2 === 0 && this.rnd() < 0.45) {
      const note = st.mel[Math.floor(this.rnd() * st.mel.length)] + 12;
      if (st.keys === 'vib') this.vibes(note, t, s * 1.5, 0.07);
      else this.epiano(note, t, s * 1.5, 0.07);
    }
    if (st.bright && bar === 7 && k === 6) [72, 76, 79, 84].forEach((m, j) => this.epiano(m + 2, t + j * 0.07, s * 3, 0.06));
  }
}

/**
 * The music on one AudioContext: volume, a small room, a compressor, the dip under sound effects
 * (ducking) and the pieces. Made once per context; when the context goes, close() it.
 */
export class MusicEngine {
  /** where the pieces go in: the volume */
  readonly input: GainNode;
  private readonly duckGain: GainNode;
  private readonly comp: DynamicsCompressorNode;
  private readonly conv: ConvolverNode;
  private readonly wet: GainNode;
  /** the small room's impulse response (also used for a piece's extra room) */
  readonly hall: AudioBuffer;
  /** a second of white noise for the hats and the wooden clock */
  readonly noise: AudioBuffer;
  private players: Player[] = [];
  private timer: unknown = null;
  private duckUntil = 0;
  private closed = false;

  constructor(readonly ctx: BaseAudioContext, volume: number, private readonly timers: Timers = realTimers) {
    const c = ctx;
    this.input = c.createGain();
    this.input.gain.value = clamp01(volume) * MAX_GAIN;
    this.duckGain = c.createGain();
    this.comp = c.createDynamicsCompressor();
    this.comp.threshold.value = -18;
    this.comp.ratio.value = 3;
    // the demo's small room: 1.6 s of noise fading away
    const len = Math.floor(c.sampleRate * 1.6);
    this.hall = c.createBuffer(2, len, c.sampleRate);
    for (let ch = 0; ch < 2; ch++) {
      const d = this.hall.getChannelData(ch);
      for (let i = 0; i < len; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 3);
    }
    this.conv = c.createConvolver();
    this.conv.buffer = this.hall;
    this.wet = c.createGain();
    this.wet.gain.value = 0.22;
    this.input.connect(this.duckGain);
    this.duckGain.connect(this.comp);
    this.duckGain.connect(this.conv);
    this.conv.connect(this.wet);
    this.wet.connect(this.comp);
    this.comp.connect(c.destination);
    this.noise = c.createBuffer(1, c.sampleRate, c.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  }

  /** the piece sounding now (not one fading out), or null */
  get track(): TrackId | null {
    const p = this.players.find((x) => x.endsAt === null);
    return p ? p.id : null;
  }

  /** the sources scheduled and not yet ended, in every piece (for the tests) */
  get liveSources(): number {
    return this.players.reduce((n, p) => n + p.live.size, 0);
  }

  /** pieces still on the engine, fading ones included (for the tests) */
  get playerCount(): number {
    return this.players.length;
  }

  /** play this piece (crossfading from the one before), or fade out with null */
  play(id: TrackId | null) {
    if (this.closed || this.track === id) return;
    const now = this.ctx.currentTime;
    for (const p of this.players) p.fadeOut(now);
    if (id) this.players.push(new Player(this, id, now));
    this.tick();
    this.run();
  }

  setVolume(volume: number) {
    if (this.closed) return;
    this.input.gain.setTargetAtTime(clamp01(volume) * MAX_GAIN, this.ctx.currentTime, 0.05);
  }

  /** a sound effect is playing for about `seconds`: the music steps back meanwhile */
  duck(seconds: number) {
    if (this.closed || !this.players.length) return;
    const now = this.ctx.currentTime;
    this.duckUntil = Math.max(this.duckUntil, now + seconds);
    const g = this.duckGain.gain;
    g.cancelScheduledValues(now);
    g.setTargetAtTime(DUCK_LEVEL, now, 0.03);
    g.setTargetAtTime(1, this.duckUntil, 0.25);
  }

  /** fade everything out; how many ms until it is silent (0: nothing was playing) */
  fadeAll(): number {
    if (this.closed || !this.players.some((p) => p.endsAt === null)) return 0;
    const now = this.ctx.currentTime;
    for (const p of this.players) p.fadeOut(now);
    return Math.ceil(FADE_S * 1000);
  }

  /** stop at once and let go of everything (the context is going away) */
  close() {
    if (this.closed) return;
    this.closed = true;
    this.stop();
    for (const p of this.players) p.dispose();
    this.players = [];
    for (const n of [this.input, this.duckGain, this.conv, this.wet, this.comp]) n.disconnect();
  }

  private run() {
    if (this.timer === null && this.players.length) this.timer = this.timers.setInterval(() => this.tick(), TICK_MS);
  }

  private stop() {
    if (this.timer !== null) this.timers.clearInterval(this.timer);
    this.timer = null;
  }

  /** the scheduler: notes for the next moment, and pieces that finished fading let go */
  tick() {
    if (this.closed) return;
    // a sleeping context does not move its clock: nothing to do until it wakes
    if (this.ctx.state !== 'running') return;
    const now = this.ctx.currentTime;
    for (const p of this.players) {
      if (p.endsAt !== null && now >= p.endsAt) p.dispose();
      else p.schedule(now);
    }
    this.players = this.players.filter((p) => !p.disposed);
    if (!this.players.length) this.stop();
  }
}

function clamp01(v: number) {
  return Number.isFinite(v) ? Math.min(1, Math.max(0, v)) : 0;
}
