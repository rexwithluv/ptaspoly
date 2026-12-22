// Tiny synthesised sound effects (WebAudio): no audio files to download.
import { ui } from './theme.svelte';
import { localStore, onceAcrossTabs } from './once';

let ctx: AudioContext | null = null;

const AC = () => window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;

/**
 * iPhone and iPad only let audio start from a tap, and after the app has been in the background
 * the old context may say «running» and still be silent. So: the context is dropped when the page
 * hides, and a new one is made, and unlocked with a moment of silence, on the next tap or key.
 */
function unlock() {
  try {
    if (!ctx || ctx.state === 'closed' || (ctx.state as string) === 'interrupted') ctx = new (AC())();
    const c = ctx;
    // a one-sample silent sound, started inside the tap, is what really opens the audio on iOS
    const src = c.createBufferSource();
    src.buffer = c.createBuffer(1, 1, 22050);
    src.connect(c.destination);
    src.start(0);
    if (c.state !== 'running') void c.resume().catch(() => {});
  } catch {
    /* no audio here: the game is silent */
  }
}

function drop() {
  const old = ctx;
  ctx = null;
  if (old && old.state !== 'closed') void old.close().catch(() => {});
}

if (typeof window !== 'undefined') {
  for (const e of ['pointerdown', 'touchend', 'keydown']) window.addEventListener(e, unlock, { capture: true, passive: true });
  // leaving the app (or the tab) drops the context: coming back starts with a fresh one
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') drop();
  });
  // back from the browser's page cache (back/forward, or the app restored by iOS)
  window.addEventListener('pageshow', (e) => {
    if ((e as PageTransitionEvent).persisted) drop();
  });
}

/** the audio context, ready to sound now; null while the system still has it asleep */
function audio(): AudioContext | null {
  // made outside a tap it may start asleep (always on iOS): it is woken by the next tap
  if (!ctx || ctx.state === 'closed') ctx = new (AC())();
  if (ctx.state !== 'running') {
    void ctx.resume().catch(() => {});
    // sounds scheduled on a sleeping context come out all at once when it wakes: skip this one
    return null;
  }
  return ctx;
}

type Kind = 'dice' | 'step' | 'coin' | 'swish' | 'chime' | 'stamp' | 'error' | 'night' | 'pray';

/**
 * Play a sound, only while the page is on screen: a tab in the background stays silent (its
 * timers are slowed down, so sounds queued there used to come out all at once, or twice, when
 * you came back).
 */
export function play(kind: Kind) {
  if (!ui.sound || document.visibilityState !== 'visible') return;
  try {
    const c = audio();
    if (!c) return;
    const now = c.currentTime;
    const tone = (f: number, t: number, d: number, type: OscillatorType = 'sine', g = 0.12) => {
      const o = c.createOscillator();
      const v = c.createGain();
      o.type = type;
      o.frequency.setValueAtTime(f, now + t);
      v.gain.setValueAtTime(g, now + t);
      v.gain.exponentialRampToValueAtTime(0.0001, now + t + d);
      o.connect(v).connect(c.destination);
      o.start(now + t);
      o.stop(now + t + d + 0.02);
    };
    const noise = (t: number, d: number, freq: number, g = 0.25) => {
      const buf = c.createBuffer(1, Math.floor(c.sampleRate * d), c.sampleRate);
      const data = buf.getChannelData(0);
      for (let i = 0; i < data.length; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / data.length);
      const src = c.createBufferSource();
      const f = c.createBiquadFilter();
      const v = c.createGain();
      src.buffer = buf;
      f.type = 'bandpass';
      f.frequency.value = freq;
      v.gain.value = g;
      src.connect(f).connect(v).connect(c.destination);
      src.start(now + t);
    };
    if (kind === 'dice') for (let i = 0; i < 7; i++) noise(i * 0.09 + Math.random() * 0.03, 0.05, 1800 + Math.random() * 1200, 0.35);
    if (kind === 'step') tone(520, 0, 0.07, 'triangle', 0.06);
    if (kind === 'coin') { tone(988, 0, 0.12, 'square', 0.05); tone(1319, 0.08, 0.35, 'square', 0.05); }
    if (kind === 'swish') noise(0, 0.35, 900, 0.2);
    if (kind === 'chime') { tone(523, 0, 0.5); tone(659, 0.1, 0.5); tone(784, 0.2, 0.6); }
    if (kind === 'stamp') { noise(0, 0.12, 300, 0.5); tone(140, 0, 0.18, 'sine', 0.2); }
    // a soft swell: for chords that should not start with a click
    const pad = (f: number, t: number, d: number, g = 0.05) => {
      const o = c.createOscillator();
      const v = c.createGain();
      o.type = 'sine';
      o.frequency.setValueAtTime(f, now + t);
      v.gain.setValueAtTime(0.0001, now + t);
      v.gain.exponentialRampToValueAtTime(g, now + t + d * 0.35);
      v.gain.exponentialRampToValueAtTime(0.0001, now + t + d);
      o.connect(v).connect(c.destination);
      o.start(now + t);
      o.stop(now + t + d + 0.02);
    };
    // «Noche de farolas»: a streetlight flickers on (two clicks and a hum), then a little night bell
    if (kind === 'night') {
      noise(0, 0.03, 2500, 0.3); noise(0.11, 0.03, 2500, 0.25);
      tone(100, 0.12, 0.5, 'sawtooth', 0.025);
      tone(784, 0.3, 0.5, 'triangle', 0.06); tone(587, 0.45, 0.7, 'triangle', 0.05);
    }
    // «Perdón divino»: a short «aaah» from a heavenly choir
    if (kind === 'pray') { for (const f of [523, 659, 784, 1047]) pad(f, 0, 1.2); pad(1319, 0.25, 1); }
    if (kind === 'error') { tone(220, 0, 0.15, 'sawtooth', 0.05); tone(180, 0.12, 0.2, 'sawtooth', 0.05); }
  } catch {
    /* audio unavailable */
  }
}

/** play a sound once for something several open tabs may notice at the same moment (see once.ts) */
export function playOnce(kind: Kind, key: string) {
  onceAcrossTabs(key, () => play(kind), { focused: document.hasFocus(), store: localStore() });
}
