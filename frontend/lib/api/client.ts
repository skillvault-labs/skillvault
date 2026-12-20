import { ApiError, toApiError } from './errors';
import { env } from '@/lib/env';

type Method = 'GET' | 'POST' | 'PATCH' | 'DELETE';

export interface RequestOptions {
  body?: unknown;
  query?: Record<string, string | number | undefined | null>;
  headers?: Record<string, string>;
  signal?: AbortSignal;
  timeoutMs?: number;
  /** GET only. Retries network errors, 429 and 5xx. */
  retries?: number;
  /** Server-side only: call the backend directly (public, unauthenticated routes). */
  direct?: boolean;
}

const DEFAULT_TIMEOUT = 15_000;

/**
 * In the browser every call goes to the same-origin `/bff` proxy, which attaches the
 * bearer token from an httpOnly cookie. Tokens never reach JavaScript.
 */
export function baseUrl(direct = false) {
  if (direct || typeof window === 'undefined') return env.apiBaseUrl.replace(/\/$/, '');
  return '/bff';
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

let refreshing: Promise<boolean> | null = null;
async function refreshSession(): Promise<boolean> {
  refreshing ??= fetch('/bff/auth/refresh', { method: 'POST', credentials: 'same-origin' })
    .then((r) => r.ok)
    .catch(() => false)
    .finally(() => { setTimeout(() => { refreshing = null; }, 0); });
  return refreshing;
}

export async function request<T>(method: Method, path: string, opts: RequestOptions = {}): Promise<T> {
  const url = new URL(baseUrl(opts.direct) + path, typeof window === 'undefined' ? 'http://internal' : window.location.origin);
  for (const [k, v] of Object.entries(opts.query ?? {})) if (v !== undefined && v !== null && v !== '') url.searchParams.set(k, String(v));
  const href = url.origin === 'http://internal' ? url.pathname + url.search : url.toString();

  const maxAttempts = method === 'GET' ? 1 + (opts.retries ?? 2) : 1;
  let lastError: ApiError | null = null;
  let triedRefresh = false;

  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(new DOMException('timeout', 'TimeoutError')), opts.timeoutMs ?? DEFAULT_TIMEOUT);
    const onAbort = () => controller.abort(opts.signal?.reason);
    opts.signal?.addEventListener('abort', onAbort, { once: true });

    try {
      const res = await fetch(href, {
        method,
        credentials: 'same-origin',
        headers: { Accept: 'application/json', ...(opts.body !== undefined ? { 'Content-Type': 'application/json' } : {}), ...opts.headers },
        body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
        signal: controller.signal,
        cache: 'no-store',
      });
      if (res.ok) {
        if (res.status === 204) return undefined as T;
        const text = await res.text();
        return (text ? JSON.parse(text) : undefined) as T;
      }
      const err = await toApiError(res);
      if (err.status === 401 && typeof window !== 'undefined' && !triedRefresh) {
        triedRefresh = true;
        if (await refreshSession()) { attempt--; continue; }
      }
      lastError = err;
      const retryable = err.status === 429 || err.status >= 500;
      if (!retryable || attempt === maxAttempts - 1) throw err;
      const retryAfter = Number(res.headers.get('retry-after'));
      await sleep(Number.isFinite(retryAfter) && retryAfter > 0 ? Math.min(retryAfter * 1000, 10_000) : 500 * 2 ** attempt);
    } catch (e) {
      if (e instanceof ApiError) throw e;
      if (opts.signal?.aborted) throw e;
      const timedOut = controller.signal.aborted;
      lastError = new ApiError({ status: 0, code: timedOut ? 'TIMEOUT' : 'NETWORK_ERROR', message: timedOut ? 'The server took too long to respond.' : 'Could not reach the SkillVault API. Check your connection.' });
      if (attempt === maxAttempts - 1) throw lastError;
      await sleep(500 * 2 ** attempt);
    } finally {
      clearTimeout(timer);
      opts.signal?.removeEventListener('abort', onAbort);
    }
  }
  throw lastError ?? new ApiError({ status: 0, code: 'UNKNOWN', message: 'Request failed.' });
}

export const api = {
  get: <T>(path: string, opts?: RequestOptions) => request<T>('GET', path, opts),
  post: <T>(path: string, body?: unknown, opts?: RequestOptions) => request<T>('POST', path, { ...opts, body }),
  patch: <T>(path: string, body?: unknown, opts?: RequestOptions) => request<T>('PATCH', path, { ...opts, body }),
  del: <T>(path: string, opts?: RequestOptions) => request<T>('DELETE', path, opts),
};
