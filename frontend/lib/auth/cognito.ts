import 'server-only';
import { env } from '@/lib/env';

/**
 * Minimal Cognito Identity Provider client (public app client, no secret).
 * Requires the app client to allow USER_PASSWORD_AUTH and REFRESH_TOKEN_AUTH.
 */
export class CognitoError extends Error {
  constructor(public code: string, message: string, public status = 400) { super(message); }
}

export function cognitoConfigured() {
  return Boolean(env.cognitoUserPoolId && env.cognitoClientId);
}

async function call<T>(target: string, payload: Record<string, unknown>): Promise<T> {
  if (!cognitoConfigured()) throw new CognitoError('NOT_CONFIGURED', 'Sign-in is not configured for this environment.', 503);
  const res = await fetch(`https://cognito-idp.${env.cognitoRegion}.amazonaws.com/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-amz-json-1.1', 'X-Amz-Target': `AWSCognitoIdentityProviderService.${target}` },
    body: JSON.stringify({ ClientId: env.cognitoClientId, ...payload }),
    cache: 'no-store',
    signal: AbortSignal.timeout(10_000),
  });
  const body = (await res.json().catch(() => ({}))) as Record<string, unknown>;
  if (!res.ok) {
    const code = String(body.__type ?? 'CognitoError').split('#').pop() ?? 'CognitoError';
    throw new CognitoError(code, friendly(code, String(body.message ?? 'Authentication failed.')), res.status >= 500 ? 502 : 400);
  }
  return body as T;
}

function friendly(code: string, fallback: string) {
  switch (code) {
    case 'NotAuthorizedException': return 'Email or password is incorrect.';
    case 'UserNotConfirmedException': return 'Confirm your email before signing in.';
    case 'UsernameExistsException': return 'An account with this email already exists.';
    case 'CodeMismatchException': return 'That confirmation code is not correct.';
    case 'ExpiredCodeException': return 'That code has expired. Request a new one.';
    case 'InvalidPasswordException': return 'Password does not meet the requirements.';
    case 'LimitExceededException':
    case 'TooManyRequestsException': return 'Too many attempts. Wait a few minutes and try again.';
    default: return fallback;
  }
}

interface AuthResult { AuthenticationResult?: { AccessToken: string; IdToken: string; RefreshToken?: string; ExpiresIn: number }; ChallengeName?: string }

export async function signIn(email: string, password: string) {
  const r = await call<AuthResult>('InitiateAuth', { AuthFlow: 'USER_PASSWORD_AUTH', AuthParameters: { USERNAME: email, PASSWORD: password } });
  if (!r.AuthenticationResult) throw new CognitoError(r.ChallengeName ?? 'CHALLENGE', 'This account needs an additional sign-in step that SkillVault does not support yet.');
  return r.AuthenticationResult;
}

export async function refresh(refreshToken: string) {
  const r = await call<AuthResult>('InitiateAuth', { AuthFlow: 'REFRESH_TOKEN_AUTH', AuthParameters: { REFRESH_TOKEN: refreshToken } });
  if (!r.AuthenticationResult) throw new CognitoError('REFRESH_FAILED', 'Session could not be refreshed.', 401);
  return r.AuthenticationResult;
}

export const signUp = (email: string, password: string, name: string) =>
  call('SignUp', { Username: email, Password: password, UserAttributes: [{ Name: 'email', Value: email }, { Name: 'name', Value: name }] });
export const confirmSignUp = (email: string, code: string) => call('ConfirmSignUp', { Username: email, ConfirmationCode: code });
export const resendCode = (email: string) => call('ResendConfirmationCode', { Username: email });
export const globalSignOut = (accessToken: string) => call('GlobalSignOut', { AccessToken: accessToken });
