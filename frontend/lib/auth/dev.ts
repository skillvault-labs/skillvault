import 'server-only';
import { SignJWT } from 'jose';

/**
 * Local development only: mints an HS256 token accepted by the backend's AUTH_MODE=dev.
 * Hard-disabled in production builds and unless SKILLVAULT_DEV_AUTH=true.
 */
export function devAuthEnabled() {
  return process.env.NODE_ENV !== 'production' && process.env.SKILLVAULT_DEV_AUTH === 'true' && Boolean(process.env.DEV_JWT_SECRET);
}

export async function mintDevToken(email: string, groups: string[] = ['candidate']) {
  if (!devAuthEnabled()) throw new Error('Dev auth disabled');
  const sub = 'dev-' + Buffer.from(email.toLowerCase()).toString('hex').slice(0, 24);
  const expiresIn = 60 * 60;
  const token = await new SignJWT({ email, 'cognito:username': email, 'cognito:groups': groups, token_use: 'access' })
    .setProtectedHeader({ alg: 'HS256' })
    .setSubject(sub)
    .setIssuer('skillvault-dev')
    .setIssuedAt()
    .setExpirationTime(`${expiresIn}s`)
    .sign(new TextEncoder().encode(process.env.DEV_JWT_SECRET));
  return { accessToken: token, expiresIn };
}
