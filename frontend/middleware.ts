import { NextResponse, type NextRequest } from 'next/server';

const PROTECTED = ['/dashboard', '/repositories', '/skills', '/interview', '/assessment', '/settings', '/onboarding', '/career', '/admin', '/skill-dna'];
const mocks = process.env.NEXT_PUBLIC_USE_MOCKS === 'true' && process.env.NODE_ENV !== 'production';

export function middleware(req: NextRequest) {
  const { pathname, search } = req.nextUrl;
  const isProtected = PROTECTED.some((p) => pathname === p || pathname.startsWith(p + '/'));
  if (!isProtected || mocks) return NextResponse.next();
  // Expired access tokens still pass here; the API returns 401 and the client refreshes or redirects.
  const hasSession = req.cookies.has('sv_at') || req.cookies.has('sv_id');
  if (hasSession) return NextResponse.next();
  const url = req.nextUrl.clone();
  url.pathname = '/login';
  url.search = `?next=${encodeURIComponent(pathname + search)}`;
  return NextResponse.redirect(url);
}

export const config = { matcher: ['/((?!_next|bff|favicon.ico|.*\\.).*)'] };
