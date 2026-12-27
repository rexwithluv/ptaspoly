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
 * A game may also bring the tracks uploaded for its board (jukebox.ts): they play instead of the
 * piece, which stays ready for when they cannot sound (no signal, or a browser that wants a tap first).
 */
import { API } from './api';
import { Jukebox, Shuffle } from './jukebox';
import { MusicEngine, type TrackId } from './music-engine';
import { musicContext, onAudioChange, onAudioDrop, onEffect } from './sound';

let want: { track: TrackId | null; volume: number; songs: number[] } = { track: null, volume: 0.45, songs: [] };
/** the piece of the menus, heard while no game asks for its own */
let menu: TrackId | null = null;
let engine: MusicEngine | null = null;
let jukebox: Jukebox | null = null;
/** the round of the uploaded tracks: it outlives the context, so coming back goes on with the same song */
let round: { key: string; order: Shuffle } | null = null;
/** the browser wants a tap before an uploaded track can sound: until then, the game's piece */
let needsTap = false;
/** something else is being listened to (a track in the administration): the music waits */
let hushed = false;
let queued = false;
/** contexts we already listen to (to start when they wake) */
const watched = new WeakSet<AudioContext>();

/**
 * Play this piece (null: fade out) at this volume (0..1). Several calls in a row count as the
 * last one, so a page that clears and sets it again in the same moment does not restart it.
 * With `songs` (ids of uploaded tracks), those at random instead of the piece.
 */
export function setMusic(track: TrackId | null, volume = want.volume, songs: number[] = []) {
  want = { track, volume, songs };
  later();
}

/** Silence while something else is listened to */
export function hushMusic(on: boolean) {
  hushed = on;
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
  const track = document.visibilityState === 'visible' && !hushed ? want.track ?? menu : null;
  const key = want.track ? want.songs.join() : '';
  if (round?.key !== key) {
    // other songs, or none any more
    leave(jukebox);
    jukebox = null;
    round = key ? { key, order: new Shuffle(want.songs) } : null;
  }
  if (!track) {
    engine?.play(null);
    jukebox?.pause();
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
  if (jukebox && jukebox.ctx !== ctx) {
    jukebox.close();
    jukebox = null;
  }
  const songs = round && round.order.current !== null && !needsTap ? round.order : null;
  if (songs) {
    engine?.play(null);
    if (!jukebox) jukebox = new Jukebox(ctx, songs, want.volume, player, stuck);
    else jukebox.setVolume(want.volume);
    jukebox.play();
    return;
  }
  jukebox?.pause();
  if (!engine) engine = new MusicEngine(ctx, want.volume);
  else engine.setVolume(want.volume);
  engine.play(track);
}

const player = { audio: () => new Audio(), url: (song: number) => `${API}/soundtrack/tracks/${song}/audio` };
function stuck(why: 'tap' | 'broken') {
  if (why === 'tap') needsTap = true;
  later();
}

/** fade it out and, once silent, let it go; how many ms that takes */
function leave(old: MusicEngine | Jukebox | null): number {
  if (!old) return 0;
  const ms = old.fadeAll();
  if (ms > 0) setTimeout(() => old.close(), ms + 100);
  else old.close();
  return ms;
}

if (typeof window !== 'undefined') {
  // every tap comes through here: the uploaded tracks try again inside it
  onAudioChange(() => {
    needsTap = false;
    later();
  });
  // the context is going (the page hides): fade out on it, and close it once silent
  onAudioDrop(() => {
    const old = [engine, jukebox];
    engine = jukebox = null;
    return Math.max(...old.map(leave));
  });
  onEffect((seconds) => {
    engine?.duck(seconds);
    jukebox?.duck(seconds);
  });
  document.addEventListener('visibilitychange', () => {
    // back on screen: the songs that did not arrive (no signal, perhaps) have another chance
    if (round?.order.current === null) round = null;
    later();
  });
}
