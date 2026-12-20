import 'server-only';
import { cookies } from 'next/headers';
import { decodeJwt } from 'jose';

/** httpOnly cookie names. Tokens are never exposed to client JavaScript or web storage. */
export const ACCESS_COOKIE = 'sv_at';
export const REFRESH_COOKIE = 'sv_rt';
export const ID_COOKIE = 'sv_id';
export const USER_COOKIE = 'sv_user'; // non-secret username needed for Cognito refresh flows

const secure = process.env.NODE_ENV === 'production';
const base = { httpOnly: true, secure, sameSite: 'lax' as const, path: '/' };

export interface TokenSet { accessToken: string; idToken?: string; refreshToken?: string; expiresIn: number; username?: string }

export async function writeSession(t: TokenSet) {
  const jar = await cookies();
  jar.set(ACCESS_COOKIE, t.accessToken, { ...base, maxAge: t.expiresIn });
  if (t.idToken) jar.set(ID_COOKIE, t.idToken, { ...base, maxAge: t.expiresIn });
  if (t.refreshToken) jar.set(REFRESH_COOKIE, t.refreshToken, { ...base, path: '/bff/auth', maxAge: 60 * 60 * 24 * 30 });
  if (t.username) jar.set(USER_COOKIE, t.username, { ...base, path: '/bff/auth', maxAge: 60 * 60 * 24 * 30 });
}

export async function clearSession() {
  const jar = await cookies();
  for (const name of [ACCESS_COOKIE, ID_COOKIE]) jar.set(name, '', { ...base, maxAge: 0 });
  for (const name of [REFRESH_COOKIE, USER_COOKIE]) jar.set(name, '', { ...base, path: '/bff/auth', maxAge: 0 });
}

export async function readAccessToken(): Promise<string | null> {
  const jar = await cookies();
  const token = jar.get(ACCESS_COOKIE)?.value;
  if (!token) return null;
  try {
    const { exp } = decodeJwt(token);
    if (exp && exp * 1000 < Date.now() + 5_000) return null;
  } catch {
    return null;
  }
  return token;
}
