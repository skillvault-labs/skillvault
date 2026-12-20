'use client';
import { toApiError } from '@/lib/api/errors';

/** Browser calls to the same-origin BFF auth routes. Tokens are set as httpOnly cookies by the server. */
export async function authPost<T = { ok: boolean }>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`/bff/auth/${path}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), credentials: 'same-origin' });
  if (!res.ok) throw await toApiError(res);
  return res.json() as Promise<T>;
}

/** Only allow same-site relative redirects after sign-in. */
export function safeNext(next: string | null, fallback = '/dashboard') {
  return next && next.startsWith('/') && !next.startsWith('//') && !next.startsWith('/bff') ? next : fallback;
}
