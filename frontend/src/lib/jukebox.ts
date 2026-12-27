/*
 * The tracks the administration uploads for a board (v3.1), played at random over the game's own
 * music. Like music-engine.ts, this file only makes sound on the context it is given: when it does,
 * and what plays if it cannot, is music.ts.
 *
 * One <audio> element plays them all, one after another: an iPhone lets an element sound because a
 * tap started it, and that permission stays with the element, not with the page.
 */
import { DUCK_LEVEL, FADE_S } from './music-engine';

/** uploaded songs are much louder than the synthesised music: at the same volume both sound alike */
const MAX_GAIN = 0.35;
/** a track that has not arrived after this long is skipped */
export const STALL_MS = 12_000;

/** Which song goes next: all of them once before any repeats, and never the same one twice in a row. */
export class Shuffle {
  private left: number[] = [];
  private songs: number[];
  /** the song now, and the second where it was left when the page was hidden */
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
  private on = false;
  private loaded: number | null = null;
  private ending = false;
  private closed = false;
  private duckUntil = 0;
  private pausing: ReturnType<typeof setTimeout> | null = null;
  private stalled: ReturnType<typeof setTimeout> | null = null;

  /** `stuck` is called when it cannot sound: the browser wants a tap first, or no song is left */
  constructor(readonly ctx: AudioContext, private readonly order: Shuffle, volume: number,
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
    this.el.addEventListener('ended', () => this.go(() => this.order.next()));
    this.el.addEventListener('error', () => this.go(() => this.order.drop()));
    this.el.addEventListener('playing', () => this.arrived());
    this.el.addEventListener('waiting', () => this.waitFor());
    this.el.addEventListener('timeupdate', () => this.nearTheEnd());
  }

  play() {
    if (this.closed || this.on) return;
    this.on = true;
    if (this.pausing) clearTimeout(this.pausing);
    this.pausing = null;
    this.start();
  }

  /** fade out and stay there: play() goes on from the same second */
  pause() {
    if (this.closed || !this.on) return;
    this.on = false;
    this.order.at = this.el.currentTime || 0;
    this.arrived();
    this.ramp(0);
    this.pausing = setTimeout(() => this.el.pause(), FADE_S * 1000);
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
    this.pause();
    return Math.ceil(FADE_S * 1000);
  }

  close() {
    if (this.closed) return;
    this.closed = true;
    this.on = false;
    this.arrived();
    if (this.pausing) clearTimeout(this.pausing);
    this.el.pause();
    this.el.removeAttribute('src');
    this.el.load(); // lets go of the download
    for (const n of [this.source, this.fader, this.volume, this.duckGain]) n.disconnect();
  }

  private go(step: () => number | null) {
    if (this.closed || this.loaded === null) return;
    this.arrived();
    this.loaded = null;
    step();
    if (this.on) this.start();
  }

  private start() {
    const song = this.order.current;
    if (song === null) {
      this.on = false;
      this.stuck('broken');
      return;
    }
    if (this.loaded !== song) {
      this.loaded = song;
      this.ending = false;
      const at = this.order.at;
      this.el.src = this.deps.url(song);
      if (at > 0) this.el.addEventListener('loadedmetadata', () => { if (this.loaded === song) this.el.currentTime = at; }, { once: true });
      this.fader.gain.cancelScheduledValues(this.ctx.currentTime);
      this.fader.gain.setValueAtTime(0, this.ctx.currentTime);
      this.waitFor();
    }
    this.ramp(1);
    this.el.play().catch((e: Error) => {
      if (this.closed || !this.on || e?.name !== 'NotAllowedError') return; // the «error» event tells the rest
      this.on = false;
      this.arrived();
      this.stuck('tap');
    });
  }

  private waitFor() {
    this.arrived();
    this.stalled = setTimeout(() => this.go(() => this.order.drop()), STALL_MS);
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
