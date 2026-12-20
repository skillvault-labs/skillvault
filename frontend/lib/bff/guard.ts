import 'server-only';
import { NextResponse, type NextRequest } from 'next/server';

/** CSRF defence for cookie-authenticated mutations: require a same-origin Origin header. */
export function sameOrigin(req: NextRequest) {
  const origin = req.headers.get('origin');
  if (!origin) return req.method === 'GET' || req.method === 'HEAD';
  try {
    return new URL(origin).host === req.headers.get('host');
  } catch {
    return false;
  }
}

export function jsonError(status: number, code: string, message: string) {
  return NextResponse.json({ error: { code, message, request_id: null } }, { status });
}
