import { type NextRequest, NextResponse } from 'next/server';
import { z } from 'zod';
import { signUp, CognitoError, cognitoConfigured } from '@/lib/auth/cognito';
import { devAuthEnabled } from '@/lib/auth/dev';
import { jsonError, sameOrigin } from '@/lib/bff/guard';

const Body = z.object({ name: z.string().trim().min(1).max(120), email: z.string().email().max(254), password: z.string().min(8).max(256) });

export async function POST(req: NextRequest) {
  if (!sameOrigin(req)) return jsonError(403, 'CSRF', 'Cross-origin request blocked.');
  const parsed = Body.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return jsonError(400, 'VALIDATION_ERROR', 'Check your name, email and password (8+ characters).');
  if (!cognitoConfigured() && devAuthEnabled()) return NextResponse.json({ ok: true, confirmationRequired: false, mode: 'dev' });
  try {
    await signUp(parsed.data.email, parsed.data.password, parsed.data.name);
    return NextResponse.json({ ok: true, confirmationRequired: true, mode: 'cognito' });
  } catch (e) {
    if (e instanceof CognitoError) return jsonError(e.status, e.code, e.message);
    return jsonError(502, 'AUTH_UNAVAILABLE', 'Registration is temporarily unavailable.');
  }
}
