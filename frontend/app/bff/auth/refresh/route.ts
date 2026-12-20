import { type NextRequest, NextResponse } from 'next/server';
import { cookies } from 'next/headers';
import { refresh, cognitoConfigured } from '@/lib/auth/cognito';
import { REFRESH_COOKIE, USER_COOKIE, clearSession, writeSession } from '@/lib/auth/session';
import { jsonError, sameOrigin } from '@/lib/bff/guard';

export async function POST(req: NextRequest) {
  if (!sameOrigin(req)) return jsonError(403, 'CSRF', 'Cross-origin request blocked.');
  const jar = await cookies();
  const rt = jar.get(REFRESH_COOKIE)?.value;
  if (!rt || !cognitoConfigured()) return jsonError(401, 'AUTHENTICATION_REQUIRED', 'Sign in again.');
  try {
    const r = await refresh(rt);
    await writeSession({ accessToken: r.AccessToken, idToken: r.IdToken, expiresIn: r.ExpiresIn, username: jar.get(USER_COOKIE)?.value });
    return NextResponse.json({ ok: true });
  } catch {
    await clearSession();
    return jsonError(401, 'AUTHENTICATION_REQUIRED', 'Sign in again.');
  }
}
