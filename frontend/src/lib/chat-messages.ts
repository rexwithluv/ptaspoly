/*
 * The messages a chat shows, when they arrive by two ways at once: the list is loaded again each time
 * something happens in the game, and what you send comes back as the answer to having sent it. Whatever
 * arrives first, each message is there once and in order.
 */
import type { WallMessage } from './types';

/** the list with a message you have just sent: a reload may have brought it already (and then that one stays) */
export function withSent(shown: WallMessage[], sent: WallMessage): WallMessage[] {
  if (shown.some((m) => m.id === sent.id)) return shown;
  return [...shown, sent].sort((a, b) => a.id - b.id);
}

/**
 * The list as it has just been loaded. One asked for before you sent something does not have it yet: yours
 * stays. Only yours: someone else's that is no longer there is gone on purpose (you blocked them).
 */
export function withLoaded(shown: WallMessage[], loaded: WallMessage[]): WallMessage[] {
  const last = loaded.length ? loaded[loaded.length - 1].id : 0;
  return [...loaded, ...shown.filter((m) => m.mine && m.id > last)];
}

/** Several loads can be on their way: call it when asking, and what it returns on arrival; false: a newer one is shown already */
export function newestOnly(): () => () => boolean {
  let asked = 0, shown = 0;
  return () => {
    const mine = ++asked;
    return () => {
      if (mine < shown) return false;
      shown = mine;
      return true;
    };
  };
}
