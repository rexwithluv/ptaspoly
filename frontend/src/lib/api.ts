import { base } from '$app/paths';

export const API = `${base}/api`;

export const UNCONFIRMED = 'ptaspoly:unconfirmed';

export class ApiError extends Error {
  constructor(public status: number, public code: string, public details: Record<string, unknown> = {}) {
    super(code);
  }
}

type Options = { method?: string; body?: unknown; signal?: AbortSignal };

/**
 * Minimal fetch wrapper. Same-origin cookies only; the custom header is our CSRF guard
 * (see backend security.csrf_problem). Returns null for 204/304.
 */
export async function api<T = any>(path: string, opts: Options = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API}${path}`, {
      method: opts.method ?? 'GET',
      credentials: 'same-origin',
      headers: {
        'X-Requested-With': 'ptaspoly',
        ...(opts.body !== undefined ? { 'Content-Type': 'application/json' } : {})
      },
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
      signal: opts.signal,
      cache: 'no-store'
    });
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e;
    throw new ApiError(0, 'network');
  }
  if (res.status === 204 || res.status === 304) return null as T;
  let data: any = null;
  try {
    data = await res.json();
  } catch {
    /* empty body */
  }
  if (!res.ok) {
    const detail = data?.detail;
    const code = typeof detail === 'object' && detail?.code ? detail.code : res.status === 422 ? 'validation' : 'generic';
    // the days to confirm the address ended while the app was open: the layout asks who you are again
    if (code === 'email_unconfirmed') window.dispatchEvent(new Event(UNCONFIRMED));
    throw new ApiError(res.status, code, typeof detail === 'object' ? detail : {});
  }
  return data as T;
}
