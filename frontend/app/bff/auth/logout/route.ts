import { type NextRequest, NextResponse } from 'next/server';
import { globalSignOut, cognitoConfigured } from '@/lib/auth/cognito';
import { clearSession, readAccessToken } from '@/lib/auth/session';
import { jsonError, sameOrigin } from '@/lib/bff/guard';

export async function POST(req: NextRequest) {
  if (!sameOrigin(req)) return jsonError(403, 'CSRF', 'Cross-origin request blocked.');
  const token = await readAccessToken();
  if (token && cognitoConfigured()) await globalSignOut(token).catch(() => undefined); // best effort; cookies are cleared regardless
  await clearSession();
  return NextResponse.json({ ok: true });
}
