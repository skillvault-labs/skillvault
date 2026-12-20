import { type NextRequest, NextResponse } from 'next/server';
import { readAccessToken } from '@/lib/auth/session';
import { jsonError, sameOrigin } from '@/lib/bff/guard';
import { env } from '@/lib/env';

/**
 * Same-origin proxy to the FastAPI backend. Attaches the bearer token from the httpOnly
 * cookie so the browser never handles tokens. Only /api/v1/* and /health are forwarded.
 */
const MAX_BODY = 256 * 1024;
const FORWARD_REQ = ['content-type', 'accept', 'idempotency-key'];
const FORWARD_RES = ['content-type', 'x-request-id', 'retry-after', 'x-ratelimit-limit', 'x-ratelimit-remaining'];

async function handle(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  const joined = '/' + path.map(encodeURIComponent).join('/');
  if (!(joined.startsWith('/api/v1/') || joined === '/health' || joined === '/ready')) return jsonError(404, 'NOT_FOUND', 'Unknown API route.');
  if (joined.startsWith('/api/v1/webhooks')) return jsonError(404, 'NOT_FOUND', 'Unknown API route.');
  if (req.method !== 'GET' && !sameOrigin(req)) return jsonError(403, 'CSRF', 'Cross-origin request blocked.');

  const headers = new Headers();
  for (const h of FORWARD_REQ) { const v = req.headers.get(h); if (v) headers.set(h, v); }
  const token = await readAccessToken();
  if (token) headers.set('authorization', `Bearer ${token}`);

  let body: ArrayBuffer | undefined;
  if (req.method !== 'GET' && req.method !== 'DELETE') {
    body = await req.arrayBuffer();
    if (body.byteLength > MAX_BODY) return jsonError(413, 'PAYLOAD_TOO_LARGE', 'Request is too large.');
  }

  let upstream: Response;
  try {
    upstream = await fetch(env.apiBaseUrl.replace(/\/$/, '') + joined + req.nextUrl.search, {
      method: req.method, headers, body, cache: 'no-store', redirect: 'manual', signal: AbortSignal.timeout(30_000),
    });
  } catch {
    return jsonError(502, 'API_UNREACHABLE', 'The SkillVault API is not reachable right now.');
  }

  const out = new Headers({ 'Cache-Control': 'no-store' });
  for (const h of FORWARD_RES) { const v = upstream.headers.get(h); if (v) out.set(h, v); }
  return new NextResponse(upstream.status === 204 ? null : upstream.body, { status: upstream.status, headers: out });
}

export { handle as GET, handle as POST, handle as PATCH, handle as DELETE };
