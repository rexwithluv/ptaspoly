/*
 * Background music, synthesised with WebAudio (no audio files): «Ascensor» and its family, one
 * piece per board and per moment of the game, and one for the menus (see soundtrack.ts for which one plays when).
 *
 * This file only makes sound on the AudioContext it is given, so the tests can drive it with a
 * fake one. Who gives it the context, and when, is music.ts.
 *
 * - Every piece is an endless loop of 8 bars of 8 eighths (a bossa, but for BoyBerry's perreo), scheduled a little ahead on the
 *   audio clock (never on the timer's clock), so it does not drift however late the timer runs.
 * - A change of piece is a crossfade (FADE_S); a piece that has faded out stops every note it
 *   still had sounding and lets go of its nodes: nothing is left hanging.
 */

export type TrackId = 'menu' | 'tui' | 'usc' | 'jail' | 'night' | 'pray' | 'auction' | 'end' | 'boyberry'
  | 'bb_jail' | 'bb_night' | 'bb_pray' | 'bb_auction' | 'bb_end';

/** a bar: the bass root and the chord on top (MIDI notes) */
type Chord = [number, number[]];

type Vowel = 'a' | 'o' | 'u' | 'e';
/**
 * A piece written by sixteenths, 16 to a bar, over the 8 bars of its chords. In the drums, x is a
 * hit and o a soft one. The melody and the voice go round every 8 bars too.
 */
type Groove = {
  kick: string;
  snare: string;
  /** the snare of the last bar; there the kick and the bass drop out in its second half */
  fill: string;
  hat: string;
  open: string;
  stab: string;
  /** hands clapping, and the wooden clock of the auctions */
  clap?: string;
  tick?: string;
  /** by bar in turn: [sixteenth, semitones over the root, length, semitones it slides from] */
  bass: [number, number, number, number?][][];
  /** by bar: [sixteenth, note, length] */
  lead: [number, number, number][][];
  /** by bar: [sixteenth, note, length, from this vowel, to this one] */
  talk: Record<number, [number, number, number, Vowel, Vowel][]>;
};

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
  /** not a bossa: a beat of its own, written by sixteenths */
  groove?: Groove;
  /** the whole piece louder or quieter (1 if absent), to match the others */
  level?: number;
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

// BoyBerry: perreo. The dembow, a fat bass that slides, a tune that sticks and a robot that says «uah»
const HOOK: Groove['lead'][number] = [[0, 76, 1], [2, 76, 1], [3, 81, 2], [6, 79, 1], [8, 76, 2], [11, 74, 1], [12, 76, 1], [14, 72, 2]];
const ANSWER: Groove['lead'][number] = [[0, 72, 1], [3, 72, 1], [6, 69, 2], [11, 69, 1], [12, 72, 1], [14, 74, 2]];
const TURN: Groove['lead'][number] = [[0, 74, 1], [3, 72, 1], [6, 71, 2], [8, 68, 2], [11, 71, 1], [14, 74, 2]];
const UAH: Groove['talk'][number] = [[8, 69, 3, 'u', 'a'], [12, 64, 3, 'a', 'o']];
const PERREO: Groove = {
  kick: 'x---x---x---x---',
  snare: '---x--x----x--x-',
  fill: '---x--x---xxx-xx',
  hat: 'o-o-o-o-o-o-o-o-',
  open: '--------------o-',
  stab: '---x--x----x--x-',
  bass: [
    [[0, 0, 3], [3, 0, 3], [6, 12, 2, 0], [8, 0, 3], [11, 0, 3], [14, 7, 2]],
    [[0, 0, 3], [3, 0, 3], [6, 7, 2], [8, 0, 3], [11, 12, 2, 0], [14, 0, 2]]
  ],
  lead: [HOOK, ANSWER, HOOK, TURN, HOOK, ANSWER, HOOK, TURN],
  talk: {
    1: UAH,
    3: [[4, 72, 2, 'e', 'e'], [7, 72, 2, 'e', 'e'], [10, 69, 5, 'u', 'a']],
    5: UAH,
    7: [[0, 71, 2, 'a', 'a'], [3, 71, 2, 'a', 'a'], [6, 68, 8, 'a', 'u']]
  }
};
const PERREO_CH: Chord[] = [[33, [57, 60, 64]], [29, [57, 60, 65]], [36, [55, 60, 64]], [31, [55, 59, 62]], [33, [57, 60, 64]], [29, [57, 60, 65]], [26, [57, 62, 65]], [28, [56, 59, 64]]];

// Its moments, in the same key so one fades into the other.
const NONE = '-'.repeat(16);
// Cruising: the same perreo from the stairs below, without its drums on top nor the voice. The chords and the tune
// come through the wall too: with only the kick and the bass, a phone had nothing it could play
const DOWNSTAIRS: Groove = { ...PERREO, snare: NONE, fill: NONE, hat: NONE, open: NONE, talk: {} };
// the dark room: slow, few notes and low ones, and somebody saying «uah» at the back
const DARK_A: Groove['lead'][number] = [[0, 57, 3], [6, 60, 2], [11, 59, 4]];
const DARK_B: Groove['lead'][number] = [[3, 64, 3], [8, 63, 2], [11, 60, 4]];
const DARK: Groove = {
  kick: 'x-----x---x-----',
  snare: '---o--x----o--x-',
  fill: '---o--x---oo--x-',
  hat: '--o---o---o---o-',
  open: NONE,
  stab: NONE,
  bass: [[[0, 0, 5], [6, 0, 3], [10, 12, 4, 0]], [[0, 0, 5], [6, -5, 3], [10, 0, 5]]],
  lead: [DARK_A, [], DARK_B, [], DARK_A, [], DARK_B, [[0, 56, 6]]],
  talk: { 1: [[8, 57, 5, 'u', 'a']], 5: [[8, 57, 5, 'o', 'u']], 7: [[8, 52, 7, 'u', 'a']] }
};
const DARK_CH: Chord[] = [[33, [57, 60, 64]], [33, [57, 60, 64]], [29, [57, 60, 65]], [28, [56, 59, 64]], [33, [57, 60, 64]], [38, [57, 62, 65]], [29, [57, 60, 65]], [28, [56, 59, 64]]];
// praying to the queen of pop: four on the floor, claps, a bass in octaves and a synth that goes up
const DISCO: Groove = {
  kick: 'x---x---x---x---',
  snare: NONE,
  fill: '------------xxxx',
  clap: '----x-------x---',
  hat: 'o-o-o-o-o-o-o-o-',
  open: '--x---x---x---x-',
  stab: '--x---x---x---x-',
  bass: [[[0, 0, 2], [2, 12, 2], [4, 0, 2], [6, 12, 2], [8, 0, 2], [10, 12, 2], [12, 0, 2], [14, 12, 2]]],
  lead: [
    [[0, 69, 2], [3, 72, 2], [6, 77, 4], [12, 76, 2], [14, 72, 2]], [[0, 74, 6], [8, 71, 3], [12, 74, 3]],
    [[0, 76, 2], [3, 72, 2], [6, 69, 4], [12, 72, 2], [14, 74, 2]], [[0, 76, 8], [10, 79, 2], [13, 76, 3]],
    [[0, 77, 2], [3, 76, 2], [6, 72, 4], [12, 76, 2], [14, 77, 2]], [[0, 79, 6], [8, 74, 3], [12, 71, 3]],
    [[0, 72, 2], [3, 76, 2], [6, 81, 6], [14, 79, 2]], [[0, 80, 4], [6, 76, 2], [8, 71, 4]]
  ],
  talk: {}
};
const DISCO_CH: Chord[] = [[29, [57, 60, 65]], [31, [55, 59, 62]], [33, [57, 60, 64]], [36, [55, 60, 64]], [29, [57, 60, 65]], [31, [55, 59, 62]], [33, [57, 60, 64]], [28, [56, 59, 64]]];
// an auction: the perreo in a hurry, with the clock on top
const HURRY: Groove = { ...PERREO, hat: 'xoxoxoxoxoxoxoxo', tick: 'x---x---x---x---', lead: [HOOK, [], HOOK, [], HOOK, [], HOOK, TURN], talk: {} };
// the end: a tone higher, clapping, a tune that climbs and the robot delighted
const CHEER: Groove['lead'][number] = [[0, 78, 1], [2, 78, 1], [3, 83, 2], [6, 86, 2], [8, 83, 1], [10, 81, 1], [11, 83, 2], [14, 86, 2]];
const CHEER_B: Groove['lead'][number] = [[0, 81, 2], [3, 78, 2], [6, 74, 2], [8, 78, 1], [11, 81, 2], [14, 83, 2]];
const up8 = (l: Groove['lead'][number], n: number): Groove['lead'][number] => l.map(([at, m, len]) => [at, m + n, len]);
const PARTY: Groove = {
  ...PERREO,
  clap: '----x-------x---',
  lead: [CHEER, CHEER_B, CHEER, up8(TURN, 2), CHEER, CHEER_B, CHEER, up8(TURN, 2)],
  talk: { 1: [[8, 71, 3, 'u', 'a'], [12, 71, 3, 'u', 'a']], 3: [[0, 74, 2, 'e', 'e'], [3, 74, 2, 'e', 'e'], [6, 71, 6, 'u', 'a']], 5: [[8, 71, 3, 'u', 'a'], [12, 71, 3, 'u', 'a']], 7: [[0, 73, 2, 'a', 'a'], [3, 73, 2, 'a', 'a'], [6, 70, 8, 'u', 'a']] }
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
  // BoyBerry: perreo
  boyberry: { bpm: 97, ch: PERREO_CH, keys: 'ep', drums: 1, mel: null, groove: PERREO, level: 0.25, cut: 20000 },
  // and its moments: Cruising, the dark room, praying, an auction and the end
  bb_jail: { bpm: 97, ch: PERREO_CH, keys: 'ep', drums: 0, mel: null, groove: DOWNSTAIRS, level: 0.32, cut: 800 },
  bb_night: { bpm: 80, ch: DARK_CH, keys: 'ep', drums: 1, mel: null, groove: DARK, level: 0.3, cut: 3200, echo: 0.3 },
  bb_pray: { bpm: 120, ch: DISCO_CH, keys: 'ep', drums: 2, mel: null, groove: DISCO, level: 0.25, cut: 20000 },
  bb_auction: { bpm: 116, ch: PERREO_CH, keys: 'ep', drums: 2, mel: null, groove: HURRY, level: 0.25, cut: 20000 },
  bb_end: { bpm: 102, ch: up(PERREO_CH, 2), keys: 'ep', drums: 2, mel: null, groove: PARTY, level: 0.25, cut: 20000 }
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
/** what makes each vowel: the three frequencies the mouth lets through */
const MOUTH: Record<Vowel, [number, number, number]> = { a: [800, 1200, 2800], o: [450, 820, 2700], u: [325, 680, 2500], e: [430, 1850, 2600] };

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
    this.bus.gain.value = this.style.level ?? 1;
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

  // --- the voices of a groove

  private osc(type: OscillatorType, freq: number, t: number, stop: number, o: { from?: number; detune?: number } = {}) {
    const n = this.engine.ctx.createOscillator();
    n.type = type;
    n.detune.value = o.detune ?? 0;
    n.frequency.setValueAtTime(o.from ?? freq, t);
    if (o.from) n.frequency.exponentialRampToValueAtTime(freq, t + 0.07); // a slide up to the note
    return this.src(n, t, stop);
  }

  /** a filter that moves from one frequency to another */
  private sweep(type: BiquadFilterType, q: number, t: number, from: number, to: number, dur: number) {
    const f = this.engine.ctx.createBiquadFilter();
    f.type = type;
    f.Q.value = q;
    f.frequency.setValueAtTime(from, t);
    f.frequency.exponentialRampToValueAtTime(to, t + dur);
    return f;
  }

  private gain(v: number) {
    const g = this.engine.ctx.createGain();
    g.gain.value = v;
    return g;
  }

  /** in, held for `dur`, and out */
  private held(t: number, a: number, v: number, dur: number, rel: number) {
    const g = this.engine.ctx.createGain();
    g.gain.setValueAtTime(SILENT, t);
    g.gain.exponentialRampToValueAtTime(v, t + a);
    g.gain.setValueAtTime(v, t + Math.max(a, dur));
    g.gain.exponentialRampToValueAtTime(SILENT, t + Math.max(a, dur) + rel);
    g.connect(this.bus);
    return g;
  }

  private snare(t: number, v = 0.4) {
    const g = this.gain(0);
    this.env(g, t, 0.001, v * 0.7, 0.09);
    this.osc('triangle', 185, t, t + 0.12).connect(g);
    g.connect(this.bus);
    this.hat(t, v, 0.13, 1700);
  }

  /** the low note of a perreo, with a little edge so a phone can play it too */
  private sub(m: number, t: number, dur: number, from?: number) {
    const g = this.held(t, 0.008, 0.25, dur, 0.06);
    const slide = { from: from === undefined ? undefined : mtof(from) };
    this.osc('sine', mtof(m), t, t + dur + 0.1, slide).connect(g);
    const edge = this.gain(0.3);
    const f = this.sweep('lowpass', 2, t, 520, 520, 0.01);
    this.osc('sawtooth', mtof(m), t, t + dur + 0.1, slide).connect(edge);
    edge.connect(f);
    f.connect(g);
  }

  /** a few hands, never quite at once */
  private clap(t: number) {
    for (const d of [0, 0.011, 0.024]) this.hat(t + d, 0.22, 0.02, 1100);
    this.hat(t + 0.036, 0.3, 0.14, 1100);
  }

  private stab(ch: number[], t: number, dur: number) {
    const f = this.sweep('lowpass', 3, t, 3000, 600, 0.18);
    const g = this.gain(0);
    for (const m of ch) for (const detune of [-9, 9]) this.osc('sawtooth', mtof(m), t, t + dur + 0.2, { detune }).connect(f);
    this.env(g, t, 0.004, 0.13, dur + 0.08);
    f.connect(g);
    g.connect(this.bus);
  }

  private pluck(m: number, t: number, dur: number) {
    const f = this.sweep('lowpass', 4, t, 4200, 800, 0.16);
    const g = this.gain(0);
    this.osc('square', mtof(m), t, t + dur + 0.3).connect(f);
    this.osc('sawtooth', mtof(m), t, t + dur + 0.3, { detune: 8 }).connect(f);
    this.env(g, t, 0.004, 0.2, dur + 0.14);
    f.connect(g);
    g.connect(this.bus);
  }

  /** a talk box: a saw through a mouth that goes from one vowel to another */
  private talk(m: number, t: number, dur: number, a: Vowel, b: Vowel) {
    const g = this.held(t, 0.02, 0.36, dur * 0.85, 0.06);
    const saws = [m, m - 12].map((n) => this.osc('sawtooth', mtof(n), t, t + dur + 0.12, { from: mtof(n - 3) }));
    [2.4, 1.56, 0.72].forEach((loud, j) => {
      const f = this.sweep('bandpass', 8, t, MOUTH[a][j], MOUTH[b][j], Math.min(dur * 0.7, 0.2));
      const x = this.gain(loud);
      for (const o of saws) o.connect(f);
      f.connect(x);
      x.connect(g);
    });
  }

  /** eighth k of a bar of a groove: its two sixteenths (x: seconds per sixteenth) */
  private playGroove(gr: Groove, bar: number, k: number, t0: number, x: number) {
    const [root, ch] = this.style.ch[bar];
    const last = bar === 7;
    for (const n of [k * 2, k * 2 + 1]) {
      const t = t0 + (n % 2) * x;
      const hit = (p: string) => (p[n] === 'x' ? 1 : p[n] === 'o' ? 0.4 : 0);
      const drop = last && n >= 8;
      if (hit(gr.kick) && !drop) this.kick(t, 0.62);
      if (hit(last ? gr.fill : gr.snare)) this.snare(t);
      if (hit(gr.hat)) this.hat(t, 0.2 * hit(gr.hat), 0.035);
      if (hit(gr.open)) this.hat(t, 0.13, 0.15, 7000);
      if (hit(gr.stab)) this.stab(ch, t, x * 1.1);
      if (gr.clap && hit(gr.clap)) this.clap(t);
      if (gr.tick && hit(gr.tick)) this.wood(t, n === 0 ? 1.1 : 0.7, n === 0 ? 1500 : 2100);
      for (const [at, semi, len, from] of gr.bass[bar % gr.bass.length])
        if (at === n && !drop) this.sub(root + semi, t, len * x * 0.92, from === undefined ? undefined : root + from);
      for (const [at, m, len] of gr.lead[bar]) if (at === n) this.pluck(m, t, len * x);
      for (const [at, m, len, a, b] of gr.talk[bar] ?? []) if (at === n) this.talk(m, t, len * x, a, b);
    }
  }

  /** eighth number i of the loop, at time t (s = seconds per eighth): the demo's `play` */
  private play(i: number, t: number, s: number) {
    const st = this.style;
    const bar = Math.floor(i / 8) % 8;
    const k = i % 8;
    const [root, ch] = st.ch[bar];
    if (st.groove) return this.playGroove(st.groove, bar, k, t, s / 2);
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
