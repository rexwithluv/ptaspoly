/** Accessible confirmation for actions that are hard to undo (see ConfirmHost.svelte). */
export type ConfirmRequest = {
  title: string;
  /** what will happen, in plain words */
  body: string;
  confirm: string;
  danger?: boolean;
};

export const confirmState = $state<{ request: ConfirmRequest | null }>({ request: null });
let resolver: ((ok: boolean) => void) | null = null;

export function askConfirm(request: ConfirmRequest): Promise<boolean> {
  resolver?.(false);
  confirmState.request = request;
  return new Promise((resolve) => (resolver = resolve));
}

export function answerConfirm(ok: boolean) {
  confirmState.request = null;
  const r = resolver;
  resolver = null;
  r?.(ok);
}
