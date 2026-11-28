import { API } from './api';

const FALLBACK_POLL_MS = 4000;

/**
 * Live updates while the page is visible.
 *
 * Opens one Server-Sent Events stream (`/me/stream`) and calls `onChange` with the ids of
 * the games whose activity changed. If the stream is not available (old browser, proxy
 * trouble, reconnecting) it falls back to calling `onChange(null)` every few seconds, which
 * callers treat as "check everything". In the background the stream is closed; push
 * notifications take over. Passing `game` tells the server this game is on screen, so it
 * does not send push notifications about it meanwhile.
 *
 * Returns a function that stops everything.
 */
export function liveUpdates(onChange: (games: string[] | null) => void, game?: string): () => void {
  let source: EventSource | null = null;
  let connected = false;
  const visible = () => document.visibilityState === 'visible';

  const open = () => {
    if (source || typeof EventSource === 'undefined') return;
    const url = `${API}/me/stream${game ? `?game=${encodeURIComponent(game)}` : ''}`;
    source = new EventSource(url, { withCredentials: true });
    source.onopen = () => (connected = true);
    source.onerror = () => (connected = false); // EventSource retries on its own; poll meanwhile
    source.addEventListener('activity', (e) => {
      connected = true;
      try {
        const data = JSON.parse((e as MessageEvent).data) as { games: Record<string, number>; removed: string[] };
        onChange([...Object.keys(data.games), ...data.removed]);
      } catch {
        onChange(null);
      }
    });
  };
  const close = () => {
    source?.close();
    source = null;
    connected = false;
  };
  const onVisibility = () => {
    if (visible()) {
      open();
      onChange(null); // catch up on whatever happened while hidden
    } else {
      close();
    }
  };
  const timer = setInterval(() => visible() && !connected && onChange(null), FALLBACK_POLL_MS);
  document.addEventListener('visibilitychange', onVisibility);
  if (visible()) open();
  return () => {
    clearInterval(timer);
    document.removeEventListener('visibilitychange', onVisibility);
    close();
  };
}
