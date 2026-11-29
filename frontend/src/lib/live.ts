import { API } from './api';

const FALLBACK_POLL_MS = 4000;

type Subscriber = { onChange: (games: string[] | null) => void; game?: string };

/*
 * One Server-Sent Events stream (`/me/stream`) per tab, shared by everyone who wants live
 * updates (the turn watcher in the layout, the games list, the open game). Each subscriber gets
 * the ids of the games whose activity changed. If the stream is not available (old browser,
 * proxy trouble, reconnecting) they get `null` every few seconds instead, which means "check
 * everything". In the background the stream is closed; push notifications take over.
 *
 * A subscriber that passes `game` tells the server that game is on screen, so it does not send
 * push notifications about it meanwhile (the stream URL carries it).
 */
const subscribers = new Set<Subscriber>();
let source: EventSource | null = null;
let sourceUrl = '';
let connected = false;
let timer: ReturnType<typeof setInterval> | null = null;

const visible = () => document.visibilityState === 'visible';
const emit = (games: string[] | null) => subscribers.forEach((s) => s.onChange(games));

function wantedUrl(): string {
  const game = [...subscribers].find((s) => s.game)?.game;
  return `${API}/me/stream${game ? `?game=${encodeURIComponent(game)}` : ''}`;
}

function close() {
  source?.close();
  source = null;
  sourceUrl = '';
  connected = false;
}

/** open, reopen (the watched game changed) or close the stream to match the subscribers */
function sync() {
  if (!subscribers.size || !visible()) {
    close();
    return;
  }
  if (typeof EventSource === 'undefined') return; // the fallback timer polls instead
  const url = wantedUrl();
  if (source && sourceUrl === url) return;
  close();
  sourceUrl = url;
  source = new EventSource(url, { withCredentials: true });
  source.onopen = () => (connected = true);
  source.onerror = () => (connected = false); // EventSource retries on its own; poll meanwhile
  source.addEventListener('activity', (e) => {
    connected = true;
    try {
      const data = JSON.parse((e as MessageEvent).data) as { games: Record<string, number>; removed: string[] };
      emit([...Object.keys(data.games), ...data.removed]);
    } catch {
      emit(null);
    }
  });
}

function onVisibility() {
  sync();
  if (visible()) emit(null); // catch up on whatever happened while hidden
}

/** Live updates while the page is visible. Returns a function that unsubscribes. */
export function liveUpdates(onChange: (games: string[] | null) => void, game?: string): () => void {
  const subscriber: Subscriber = { onChange, game };
  subscribers.add(subscriber);
  if (!timer) {
    timer = setInterval(() => visible() && !connected && emit(null), FALLBACK_POLL_MS);
    document.addEventListener('visibilitychange', onVisibility);
  }
  sync();
  return () => {
    subscribers.delete(subscriber);
    sync();
    if (!subscribers.size && timer) {
      clearInterval(timer);
      timer = null;
      document.removeEventListener('visibilitychange', onVisibility);
    }
  };
}
