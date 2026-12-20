import { type NextRequest, NextResponse } from 'next/server';
import { z } from 'zod';
import { signIn, CognitoError, cognitoConfigured } from '@/lib/auth/cognito';
import { devAuthEnabled, mintDevToken } from '@/lib/auth/dev';
import { writeSession } from '@/lib/auth/session';
import { jsonError, sameOrigin } from '@/lib/bff/guard';

const Body = z.object({ email: z.string().email().max(254), password: z.string().min(1).max(256) });

export async function POST(req: NextRequest) {
  if (!sameOrigin(req)) return jsonError(403, 'CSRF', 'Cross-origin request blocked.');
  const parsed = Body.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return jsonError(400, 'VALIDATION_ERROR', 'Enter a valid email and password.');
  const { email, password } = parsed.data;
  try {
    if (!cognitoConfigured() && devAuthEnabled()) {
      const t = await mintDevToken(email);
      await writeSession({ ...t, username: email });
      return NextResponse.json({ ok: true, mode: 'dev' });
    }
    const r = await signIn(email, password);
    await writeSession({ accessToken: r.AccessToken, idToken: r.IdToken, refreshToken: r.RefreshToken, expiresIn: r.ExpiresIn, username: email });
    return NextResponse.json({ ok: true, mode: 'cognito' });
  } catch (e) {
    if (e instanceof CognitoError) return jsonError(e.status, e.code, e.message);
    return jsonError(502, 'AUTH_UNAVAILABLE', 'Sign-in is temporarily unavailable.');
  }
}
