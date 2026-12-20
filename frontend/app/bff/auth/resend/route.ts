import { type NextRequest, NextResponse } from 'next/server';
import { z } from 'zod';
import { resendCode, CognitoError } from '@/lib/auth/cognito';
import { jsonError, sameOrigin } from '@/lib/bff/guard';

export async function POST(req: NextRequest) {
  if (!sameOrigin(req)) return jsonError(403, 'CSRF', 'Cross-origin request blocked.');
  const parsed = z.object({ email: z.string().email() }).safeParse(await req.json().catch(() => null));
  if (!parsed.success) return jsonError(400, 'VALIDATION_ERROR', 'Enter a valid email.');
  try {
    await resendCode(parsed.data.email);
    return NextResponse.json({ ok: true });
  } catch (e) {
    if (e instanceof CognitoError) return jsonError(e.status, e.code, e.message);
    return jsonError(502, 'AUTH_UNAVAILABLE', 'Could not resend the code.');
  }
}
