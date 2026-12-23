/*
 * The background music. The game page says which piece (or none) and at what volume with setMusic();
 * the layout does the same for the rest of the app with setMenuMusic(). The game's piece goes first,
 * and the menus' one plays while the game asks for none, so changing screens never restarts it and
 * going into a game is a crossfade. This module decides when it can really sound:
 * - only with the page on screen: hiding the tab or the app fades it out, coming back fades it in;
 * - only once audio is allowed: before the first tap or key it waits, and starts on that tap;
 * - on the context shared with the sound effects (sound.ts), with its iPhone fix: when that
 *   context is dropped the music fades out on it and starts again on the next one;
 * - a step back (ducking) while a sound effect plays.
 */
import { MusicEngine, type TrackId } from './music-engine';
import { musicContext, onAudioChange, onAudioDrop, onEffect } from './sound';

let want: { track: TrackId | null; volume: number } = { track: null, volume: 0.45 };
/** the piece of the menus, heard while no game asks for its own */
let menu: TrackId | null = null;
let engine: MusicEngine | null = null;
let queued = false;
/** contexts we already listen to (to start when they wake) */
const watched = new WeakSet<AudioContext>();

/**
 * Play this piece (null: fade out) at this volume (0..1). Several calls in a row count as the
 * last one, so a page that clears and sets it again in the same moment does not restart it.
 */
export function setMusic(track: TrackId | null, volume = want.volume) {
  want = { track, volume };
  later();
}

/** The piece for the screens outside a game (null: none), at the same volume as the rest */
export function setMenuMusic(track: TrackId | null, volume = want.volume) {
  menu = track;
  want.volume = volume;
  later();
}

function later() {
  if (queued) return;
  queued = true;
  queueMicrotask(() => {
    queued = false;
    sync();
  });
}

function sync() {
  const track = document.visibilityState === 'visible' ? want.track ?? menu : null;
  if (!track) {
    engine?.play(null);
    return;
  }
  const ctx = musicContext();
  if (!ctx) return; // no tap yet: onAudioChange calls back after the first one
  if (engine && engine.ctx !== ctx) {
    // a new context (the iPhone fix made one): the old music goes with the old one
    engine.close();
    engine = null;
  }
  if (ctx.state !== 'running') {
    // asleep until a tap (iOS) or until the browser lets it: start as soon as it wakes
    if (!watched.has(ctx)) {
      watched.add(ctx);
      ctx.addEventListener('statechange', later);
    }
    // (and when resume() says so: older Safari has no «statechange»)
    void ctx.resume().then(() => ctx.state === 'running' && later(), () => {});
    return;
  }
  if (!engine) engine = new MusicEngine(ctx, want.volume);
  else engine.setVolume(want.volume);
  engine.play(track);
}

if (typeof window !== 'undefined') {
  onAudioChange(later);
  // the context is going (the page hides): fade out on it, and close it once silent
  onAudioDrop(() => {
    const old = engine;
    engine = null;
    if (!old) return 0;
    const ms = old.fadeAll();
    if (ms > 0) setTimeout(() => old.close(), ms + 100);
    else old.close();
    return ms;
  });
  onEffect((seconds) => engine?.duck(seconds));
  document.addEventListener('visibilitychange', later);
}
