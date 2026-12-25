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

export type TrackId = 'menu' | 'tui' | 'usc' | 'jail' | 'night' | 'pray' | 'auction' | 'end' | 'boyberry';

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
  // BoyBerry: the disco downstairs heard from the street: the thump comes through, the rest is muffled
  boyberry: { bpm: 116, ch: MIN, keys: 'ep', drums: 1, mel: MPENT, disco: true, cut: 950, echo: 0.1 }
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

  /** eighth number i of the loop, at time t (s = seconds per eighth): the demo's `play` */
  private play(i: number, t: number, s: number) {
    const st = this.style;
    const bar = Math.floor(i / 8) % 8;
    const k = i % 8;
    const [root, ch] = st.ch[bar];
    if (st.keys === 'organ') {
      if (k === 0) {
        ch.forEach((m) => this.organ(m, t, s * 8));
        this.organ(root, t, s * 8, 0.03);
      }
      return;
    }
    if (st.disco) {
      if (k % 2 === 0) this.kick(t);
      else this.bass(k === 3 || k === 7 ? root : root - 12, t, s * 0.9, 0.3);
      this.hat(t, k % 2 ? 0.05 : 0.02, 0.05, 5000);
      if (k === 2 || k === 5) ch.forEach((m) => this.epiano(m, t, s * 0.7, 0.1));
      if (bar % 2 === 1 && k % 2 === 0 && this.rnd() < 0.5) this.epiano(st.mel![Math.floor(this.rnd() * st.mel!.length)] + 12, t, s * 1.5, 0.12);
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
