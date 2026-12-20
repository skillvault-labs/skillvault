import { type NextRequest, NextResponse } from 'next/server';
import { z } from 'zod';
import { confirmSignUp, CognitoError } from '@/lib/auth/cognito';
import { jsonError, sameOrigin } from '@/lib/bff/guard';

const Body = z.object({ email: z.string().email(), code: z.string().trim().regex(/^\d{4,8}$/) });

export async function POST(req: NextRequest) {
  if (!sameOrigin(req)) return jsonError(403, 'CSRF', 'Cross-origin request blocked.');
  const parsed = Body.safeParse(await req.json().catch(() => null));
  if (!parsed.success) return jsonError(400, 'VALIDATION_ERROR', 'Enter the numeric code from your email.');
  try {
    await confirmSignUp(parsed.data.email, parsed.data.code);
    return NextResponse.json({ ok: true });
  } catch (e) {
    if (e instanceof CognitoError) return jsonError(e.status, e.code, e.message);
    return jsonError(502, 'AUTH_UNAVAILABLE', 'Confirmation is temporarily unavailable.');
  }
}
