import { NextResponse } from 'next/server';
import { cognitoConfigured } from '@/lib/auth/cognito';
import { devAuthEnabled } from '@/lib/auth/dev';
import { readAccessToken } from '@/lib/auth/session';

/** Reports whether a session cookie exists and which auth mode is active. Never returns the token. */
export async function GET() {
  const token = await readAccessToken();
  const mode = cognitoConfigured() ? 'cognito' : devAuthEnabled() ? 'dev' : 'unconfigured';
  return NextResponse.json({ authenticated: Boolean(token), mode }, { headers: { 'Cache-Control': 'no-store' } });
}
