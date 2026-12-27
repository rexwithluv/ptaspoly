/*
 * The tracks the administration uploads for a board (v3.1), played at random instead of the game's
 * own music. Each moment has its round (Shuffle), which waits where it was left. Like music-engine.ts, this file only makes sound on the context it is given: when it does,
 * and what plays if it cannot, is music.ts.
 *
 * One <audio> element plays them all, one after another: an iPhone lets an element sound because a
 * tap started it, and that permission stays with the element, not with the page.
 */
import { DUCK_LEVEL, FADE_S } from './music-engine';

/** uploaded songs are much louder than the synthesised music: at the same volume both sound alike */
const MAX_GAIN = 0.18;
/** a track that has not arrived after this long is skipped */
export const STALL_MS = 12_000;

/** Which song goes next: all of them once before any repeats, and never the same one twice in a row. */
export class Shuffle {
  private left: number[] = [];
  private songs: number[];
  /** the song now, and the second where it was left (another moment came, or the page was hidden) */
  current: number | null = null;
  at = 0;

  constructor(songs: number[], private readonly random: () => number = Math.random) {
    this.songs = [...new Set(songs)];
    this.next();
  }

  next(): number | null {
    if (!this.left.length) {
      this.left = [...this.songs];
      for (let i = this.left.length - 1; i > 0; i--) {
        const j = Math.floor(this.random() * (i + 1));
        [this.left[i], this.left[j]] = [this.left[j], this.left[i]];
      }
      // a new round does not start with the song that has just ended
      if (this.left.length > 1 && this.left[0] === this.current) this.left.push(this.left.shift()!);
    }
    this.at = 0;
    return (this.current = this.left.shift() ?? null);
  }

  /** the song now does not play: out of the round, and on to the next one (null: none left) */
  drop(): number | null {
    this.songs = this.songs.filter((s) => s !== this.current);
    this.left = this.left.filter((s) => s !== this.current);
    return this.next();
  }
}

export type Deps = {
  audio: () => HTMLAudioElement;
  url: (song: number) => string;
};

export class Jukebox {
  private readonly el: HTMLAudioElement;
  private readonly source: MediaElementAudioSourceNode;
  private readonly fader: GainNode;
  private readonly volume: GainNode;
  private readonly duckGain: GainNode;
  /** the round on the element, and the one that should sound (null: silence); different while one fades out */
  private order: Shuffle | null = null;
  private target: Shuffle | null = null;
  private loaded: number | null = null;
  private ending = false;
  private closed = false;
  private duckUntil = 0;
  private fading: ReturnType<typeof setTimeout> | null = null;
  private stalled: ReturnType<typeof setTimeout> | null = null;

  /** `stuck` is called when it cannot sound: the browser wants a tap first, or no song is left */
  constructor(readonly ctx: AudioContext, volume: number,
    private readonly deps: Deps, private readonly stuck: (why: 'tap' | 'broken') => void) {
    this.el = deps.audio();
    this.el.preload = 'auto';
    this.source = ctx.createMediaElementSource(this.el);
    this.fader = ctx.createGain();
    this.fader.gain.value = 0;
    this.volume = ctx.createGain();
    this.volume.gain.value = volume * MAX_GAIN;
    this.duckGain = ctx.createGain();
    this.source.connect(this.fader);
    this.fader.connect(this.volume);
    this.volume.connect(this.duckGain);
    this.duckGain.connect(ctx.destination);
    this.el.addEventListener('ended', () => this.go((o) => o.next()));
    this.el.addEventListener('error', () => this.go((o) => o.drop()));
    this.el.addEventListener('playing', () => this.arrived());
    this.el.addEventListener('waiting', () => this.waitFor());
    this.el.addEventListener('timeupdate', () => this.nearTheEnd());
  }

  /** whether what is on the element should sound (and is not on its way out) */
  private get on() {
    return this.target !== null && this.target === this.order;
  }

  /** This round (null: silence). What sounds fades out first, and goes on from the same second when its round is back. */
  play(round: Shuffle | null) {
    if (this.closed || round === this.target) return;
    const sounding = this.on;
    this.target = round;
    if (this.on) {
      // back before it was silent
      if (this.fading) clearTimeout(this.fading);
      this.fading = null;
      this.start();
    } else if (sounding) {
      this.keep();
      this.arrived();
      this.ramp(0);
      this.fading = setTimeout(() => this.swap(), FADE_S * 1000);
    } else if (!this.fading) this.swap();
  }

  /**
   * To be called inside a tap while nothing sounds yet: the element gets the iPhone's permission
   * now, for the moment that comes later without a tap (an auction that opens).
   */
  ready() {
    if (this.closed || this.target || this.loaded !== null) return;
    this.el.play().catch(() => {});
    this.el.pause();
  }

  private keep() {
    if (this.order && this.loaded !== null) this.order.at = this.el.currentTime || 0;
  }

  /** what was sounding is silent now: the next round, if there is one */
  private swap() {
    this.fading = null;
    this.keep();
    this.el.pause();
    if (!this.target) return;
    this.order = this.target;
    this.loaded = null;
    this.start();
  }

  setVolume(volume: number) {
    if (!this.closed) this.volume.gain.setTargetAtTime(volume * MAX_GAIN, this.ctx.currentTime, 0.05);
  }

  /** a sound effect is playing for about `seconds`: the music steps back meanwhile */
  duck(seconds: number) {
    if (this.closed || !this.on) return;
    const now = this.ctx.currentTime;
    this.duckUntil = Math.max(this.duckUntil, now + seconds);
    const g = this.duckGain.gain;
    g.cancelScheduledValues(now);
    g.setTargetAtTime(DUCK_LEVEL, now, 0.03);
    g.setTargetAtTime(1, this.duckUntil, 0.25);
  }

  /** the page is going: fade out, and say how many ms that takes (0: it was not sounding) */
  fadeAll(): number {
    if (this.closed || !this.on) return 0;
    this.play(null);
    this.order = null; // from here on the round belongs to the player of the next context
    return Math.ceil(FADE_S * 1000);
  }

  close() {
    if (this.closed) return;
    if (this.on || this.fading) this.keep();
    this.closed = true;
    this.target = null;
    this.arrived();
    if (this.fading) clearTimeout(this.fading);
    this.el.pause();
    this.el.removeAttribute('src');
    this.el.load(); // lets go of the download
    for (const n of [this.source, this.fader, this.volume, this.duckGain]) n.disconnect();
  }

  private go(step: (order: Shuffle) => number | null) {
    if (this.closed || !this.order || this.loaded === null) return;
    this.arrived();
    this.loaded = null;
    step(this.order);
    if (this.on) this.start();
  }

  private start() {
    const order = this.order!;
    const song = order.current;
    this.ending = false;
    if (song === null) {
      this.target = null;
      this.stuck('broken');
      return;
    }
    if (this.loaded !== song) {
      this.loaded = song;
      const at = order.at;
      this.el.src = this.deps.url(song);
      if (at > 0) this.el.addEventListener('loadedmetadata', () => { if (this.loaded === song) this.el.currentTime = at; }, { once: true });
      this.fader.gain.cancelScheduledValues(this.ctx.currentTime);
      this.fader.gain.setValueAtTime(0, this.ctx.currentTime);
      this.waitFor();
    }
    this.ramp(1);
    this.el.play().catch((e: Error) => {
      if (this.closed || this.order !== order || !this.on || e?.name !== 'NotAllowedError') return; // the «error» event tells the rest
      this.target = null;
      this.arrived();
      this.stuck('tap');
    });
  }

  private waitFor() {
    this.arrived();
    if (this.on) this.stalled = setTimeout(() => this.go((o) => o.drop()), STALL_MS);
  }

  private arrived() {
    if (this.stalled) clearTimeout(this.stalled);
    this.stalled = null;
  }

  private nearTheEnd() {
    const left = this.el.duration - this.el.currentTime;
    if (!this.on || this.ending || !(left < FADE_S)) return; // (an unknown length is NaN: no fade)
    this.ending = true;
    this.ramp(0, Math.max(0.05, left));
  }

  private ramp(to: number, seconds = FADE_S) {
    const g = this.fader.gain;
    const now = this.ctx.currentTime;
    const from = g.value;
    g.cancelScheduledValues(now);
    g.setValueAtTime(from, now);
    g.linearRampToValueAtTime(to, now + seconds);
  }
}
