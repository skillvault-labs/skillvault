/**
 * Direct AWS Cognito User Pools public client authentication (no AWS credentials,
 * no client secrets, no backend secrets).
 *
 * Uses Cognito's public JSON-RPC endpoint for SignUp, ConfirmSignUp,
 * ResendConfirmationCode, InitiateAuth (USER_PASSWORD_AUTH / REFRESH_TOKEN_AUTH),
 * and GlobalSignOut.
 */

import { getAppConfig } from './config';

export interface AuthSession {
  accessToken: string;
  idToken: string;
  refreshToken: string | null;
  expiresAt: number; // Unix ms
  email: string | null;
  sub: string | null;
}

const SESSION_KEY = 'skillvault.auth.session.v1';

function cognitoEndpoint(region: string): string {
  return `https://cognito-idp.${region}.amazonaws.com/`;
}

export class CognitoError extends Error {
  readonly code: string;
  constructor(code: string, message: string) {
    super(message);
    this.name = 'CognitoError';
    this.code = code;
  }
}

function decodeJwtPayload(token: string): Record<string, unknown> | null {
  try {
    const parts = token.split('.');
    if (parts.length !== 3) return null;
    const base64 = parts[1].replace(/-/g, '+').replace(/_/g, '/');
    const padded = base64 + '='.repeat((4 - (base64.length % 4)) % 4);
    const json = atob(padded);
    return JSON.parse(json) as Record<string, unknown>;
  } catch {
    return null;
  }
}

export function isSessionExpired(session: AuthSession | null, skewMs = 30_000): boolean {
  if (!session) return true;
  return Date.now() >= session.expiresAt - skewMs;
}

export function loadStoredSession(): AuthSession | null {
  try {
    const raw = window.sessionStorage.getItem(SESSION_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<AuthSession>;
    if (
      typeof parsed.accessToken !== 'string' ||
      typeof parsed.idToken !== 'string' ||
      typeof parsed.expiresAt !== 'number'
    ) {
      return null;
    }
    return {
      accessToken: parsed.accessToken,
      idToken: parsed.idToken,
      refreshToken: typeof parsed.refreshToken === 'string' ? parsed.refreshToken : null,
      expiresAt: parsed.expiresAt,
      email: typeof parsed.email === 'string' ? parsed.email : null,
      sub: typeof parsed.sub === 'string' ? parsed.sub : null,
    };
  } catch {
    return null;
  }
}

export function saveStoredSession(session: AuthSession | null): void {
  try {
    if (!session) {
      window.sessionStorage.removeItem(SESSION_KEY);
      return;
    }
    window.sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
  } catch {
    // Ignore storage quota/privacy-mode errors; in-memory state still works.
  }
}

async function callCognito<T>(target: string, body: Record<string, unknown>): Promise<T> {
  const cfg = getAppConfig();
  if (!cfg.isCognitoConfigured) {
    throw new CognitoError(
      'COGNITO_NOT_CONFIGURED',
      'AWS Cognito is not configured in this environment. Set VITE_COGNITO_REGION and VITE_COGNITO_USER_POOL_CLIENT_ID.',
    );
  }

  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), cfg.apiTimeoutMs);
  try {
    const response = await fetch(cognitoEndpoint(cfg.cognitoRegion), {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-amz-json-1.1',
        'X-Amz-Target': `AWSCognitoIdentityProviderService.${target}`,
      },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    const data = (await response.json().catch(() => ({}))) as Record<string, unknown>;
    if (!response.ok) {
      const rawType = typeof data.__type === 'string' ? data.__type : 'CognitoError';
      const code = rawType.includes('#') ? rawType.split('#').pop()! : rawType;
      const message =
        typeof data.message === 'string'
          ? data.message
          : typeof data.Message === 'string'
            ? data.Message
            : 'Authentication request failed.';
      throw new CognitoError(code, message);
    }
    return data as T;
  } catch (err) {
    if (err instanceof CognitoError) throw err;
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new CognitoError('TIMEOUT', 'Authentication service timed out. Please try again.');
    }
    throw new CognitoError('NETWORK_ERROR', 'Unable to reach AWS Cognito. Check your connection.');
  } finally {
    window.clearTimeout(timer);
  }
}

function buildSessionFromResult(
  result: {
    AccessToken: string;
    IdToken: string;
    RefreshToken?: string;
    ExpiresIn: number;
  },
  fallbackRefreshToken: string | null = null,
): AuthSession {
  const idClaims = decodeJwtPayload(result.IdToken);
  const accessClaims = decodeJwtPayload(result.AccessToken);
  const email = typeof idClaims?.email === 'string' ? idClaims.email : null;
  const sub =
    typeof accessClaims?.sub === 'string'
      ? accessClaims.sub
      : typeof idClaims?.sub === 'string'
        ? idClaims.sub
        : null;
  return {
    accessToken: result.AccessToken,
    idToken: result.IdToken,
    refreshToken: result.RefreshToken ?? fallbackRefreshToken,
    expiresAt: Date.now() + result.ExpiresIn * 1000,
    email,
    sub,
  };
}

export async function cognitoSignUp(email: string, password: string, displayName?: string): Promise<{ userConfirmed: boolean }> {
  const cfg = getAppConfig();
  const attributes = [{ Name: 'email', Value: email.trim() }];
  if (displayName?.trim()) {
    attributes.push({ Name: 'name', Value: displayName.trim() });
  }
  const resp = await callCognito<{ UserConfirmed?: boolean }>('SignUp', {
    ClientId: cfg.cognitoClientId,
    Username: email.trim(),
    Password: password,
    UserAttributes: attributes,
  });
  return { userConfirmed: Boolean(resp.UserConfirmed) };
}

export async function cognitoConfirmSignUp(email: string, code: string): Promise<void> {
  const cfg = getAppConfig();
  await callCognito('ConfirmSignUp', {
    ClientId: cfg.cognitoClientId,
    Username: email.trim(),
    ConfirmationCode: code.trim(),
  });
}

export async function cognitoResendConfirmationCode(email: string): Promise<void> {
  const cfg = getAppConfig();
  await callCognito('ResendConfirmationCode', {
    ClientId: cfg.cognitoClientId,
    Username: email.trim(),
  });
}

export async function cognitoSignIn(email: string, password: string): Promise<AuthSession> {
  const cfg = getAppConfig();
  const resp = await callCognito<{
    AuthenticationResult?: {
      AccessToken: string;
      IdToken: string;
      RefreshToken?: string;
      ExpiresIn: number;
    };
    ChallengeName?: string;
  }>('InitiateAuth', {
    AuthFlow: 'USER_PASSWORD_AUTH',
    ClientId: cfg.cognitoClientId,
    AuthParameters: {
      USERNAME: email.trim(),
      PASSWORD: password,
    },
  });
  if (!resp.AuthenticationResult) {
    throw new CognitoError(
      resp.ChallengeName ?? 'CHALLENGE_REQUIRED',
      `Additional verification challenge required (${resp.ChallengeName ?? 'unknown'}).`,
    );
  }
  const session = buildSessionFromResult(resp.AuthenticationResult);
  saveStoredSession(session);
  return session;
}

export async function cognitoRefreshSession(refreshToken: string): Promise<AuthSession> {
  const cfg = getAppConfig();
  const resp = await callCognito<{
    AuthenticationResult?: {
      AccessToken: string;
      IdToken: string;
      ExpiresIn: number;
    };
  }>('InitiateAuth', {
    AuthFlow: 'REFRESH_TOKEN_AUTH',
    ClientId: cfg.cognitoClientId,
    AuthParameters: {
      REFRESH_TOKEN: refreshToken,
    },
  });
  if (!resp.AuthenticationResult) {
    throw new CognitoError('REFRESH_FAILED', 'Session could not be refreshed. Please sign in again.');
  }
  const session = buildSessionFromResult(resp.AuthenticationResult, refreshToken);
  saveStoredSession(session);
  return session;
}

export async function cognitoSignOut(accessToken: string | null): Promise<void> {
  saveStoredSession(null);
  if (!accessToken) return;
  try {
    await callCognito('GlobalSignOut', { AccessToken: accessToken });
  } catch {
    // Always clear local session even if remote revocation fails.
  }
}
