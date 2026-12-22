// Tiny synthesised sound effects (WebAudio): no audio files to download.
import { ui } from './theme.svelte';

let ctx: AudioContext | null = null;

type Kind = 'dice' | 'step' | 'coin' | 'swish' | 'chime' | 'stamp' | 'error';

/**
 * Play a sound, only while the page is on screen: a tab in the background stays silent (its
 * timers are slowed down, so sounds queued there used to come out all at once, or twice, when
 * you came back).
 */
export function play(kind: Kind) {
  if (!ui.sound || document.visibilityState !== 'visible') return;
  try {
    ctx = ctx ?? new (window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext)();
    const c = ctx;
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
    if (kind === 'error') { tone(220, 0, 0.15, 'sawtooth', 0.05); tone(180, 0.12, 0.2, 'sawtooth', 0.05); }
  } catch {
    /* audio unavailable */
  }
}

/**
 * Play a sound once for something that may be noticed by several open tabs at the same time
 * (the same game open twice): the first tab claims `key` and the others stay quiet.
 */
export function playOnce(kind: Kind, key: string) {
  const mark = `ptaspoly.sound.${key}`;
  /** the mark is for tabs that notice it later; it may take a moment to reach the other tabs */
  const claim = (): boolean => {
    try {
      const last = Number(localStorage.getItem(mark) ?? 0);
      if (Date.now() - last < 60_000) return false;
      localStorage.setItem(mark, String(Date.now()));
      // old marks are not needed after a minute
      for (let i = localStorage.length - 1; i >= 0; i--) {
        const k = localStorage.key(i);
        if (k?.startsWith('ptaspoly.sound.') && Date.now() - Number(localStorage.getItem(k) ?? 0) > 60_000) localStorage.removeItem(k);
      }
    } catch {
      /* storage unavailable: play it anyway */
    }
    return true;
  };
  // tabs that notice it at the same moment: a lock shared by the tabs decides, and is kept a little
  // while so the mark has reached the others when it is free again
  const locks = typeof navigator !== 'undefined' ? navigator.locks : undefined;
  if (!locks) {
    if (claim()) play(kind);
    return;
  }
  locks
    .request(mark, { ifAvailable: true }, async (lock) => {
      if (!lock || !claim()) return;
      play(kind);
      await new Promise((r) => setTimeout(r, 3000));
    })
    .catch(() => {});
}
