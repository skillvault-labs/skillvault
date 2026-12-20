import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { SkillVaultApiClient } from '../lib/apiClient';
import {
  cognitoConfirmSignUp,
  cognitoRefreshSession,
  cognitoResendConfirmationCode,
  cognitoSignIn,
  cognitoSignOut,
  cognitoSignUp,
  isSessionExpired,
  loadStoredSession,
  saveStoredSession,
  type AuthSession,
} from '../lib/cognito';
import { getAppConfig } from '../lib/config';

export interface AuthContextValue {
  session: AuthSession | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  sessionExpiredMessage: string | null;
  isCognitoConfigured: boolean;
  api: SkillVaultApiClient;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (email: string, password: string, displayName?: string) => Promise<{ userConfirmed: boolean }>;
  confirmSignUp: (email: string, code: string) => Promise<void>;
  resendCode: (email: string) => Promise<void>;
  signOut: () => Promise<void>;
  clearExpiredMessage: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<AuthSession | null>(() => {
    const stored = loadStoredSession();
    if (!stored) return null;
    if (isSessionExpired(stored) && !stored.refreshToken) {
      saveStoredSession(null);
      return null;
    }
    return stored;
  });
  const [isLoading, setIsLoading] = useState(false);
  const [sessionExpiredMessage, setSessionExpiredMessage] = useState<string | null>(null);
  const sessionRef = useRef<AuthSession | null>(session);
  sessionRef.current = session;

  const isCognitoConfigured = getAppConfig().isCognitoConfigured;

  const handleUnauthorized = useCallback(() => {
    saveStoredSession(null);
    setSession(null);
    setSessionExpiredMessage('Your session has expired. Please sign in again.');
  }, []);

  const getAccessToken = useCallback(async (): Promise<string | null> => {
    const current = sessionRef.current;
    if (!current) return null;
    if (!isSessionExpired(current)) {
      return current.accessToken;
    }
    if (current.refreshToken) {
      try {
        const refreshed = await cognitoRefreshSession(current.refreshToken);
        setSession(refreshed);
        return refreshed.accessToken;
      } catch {
        handleUnauthorized();
        return null;
      }
    }
    handleUnauthorized();
    return null;
  }, [handleUnauthorized]);

  // Periodically check token expiry while tab is open
  useEffect(() => {
    if (!session) return;
    const interval = window.setInterval(() => {
      const current = sessionRef.current;
      if (current && isSessionExpired(current) && !current.refreshToken) {
        handleUnauthorized();
      }
    }, 30_000);
    return () => window.clearInterval(interval);
  }, [session, handleUnauthorized]);

  const api = useMemo(
    () =>
      new SkillVaultApiClient({
        getAccessToken,
        onUnauthorized: handleUnauthorized,
      }),
    [getAccessToken, handleUnauthorized],
  );

  const signIn = useCallback(async (email: string, password: string) => {
    setIsLoading(true);
    setSessionExpiredMessage(null);
    try {
      const next = await cognitoSignIn(email, password);
      setSession(next);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const signUp = useCallback(async (email: string, password: string, displayName?: string) => {
    setIsLoading(true);
    try {
      return await cognitoSignUp(email, password, displayName);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const confirmSignUp = useCallback(async (email: string, code: string) => {
    setIsLoading(true);
    try {
      await cognitoConfirmSignUp(email, code);
    } finally {
      setIsLoading(false);
    }
  }, []);

  const resendCode = useCallback(async (email: string) => {
    await cognitoResendConfirmationCode(email);
  }, []);

  const signOut = useCallback(async () => {
    const token = sessionRef.current?.accessToken ?? null;
    setSession(null);
    setSessionExpiredMessage(null);
    await cognitoSignOut(token);
  }, []);

  const clearExpiredMessage = useCallback(() => setSessionExpiredMessage(null), []);

  const value = useMemo<AuthContextValue>(
    () => ({
      session,
      isAuthenticated: Boolean(session && (!isSessionExpired(session) || session.refreshToken)),
      isLoading,
      sessionExpiredMessage,
      isCognitoConfigured,
      api,
      signIn,
      signUp,
      confirmSignUp,
      resendCode,
      signOut,
      clearExpiredMessage,
    }),
    [
      session,
      isLoading,
      sessionExpiredMessage,
      isCognitoConfigured,
      api,
      signIn,
      signUp,
      confirmSignUp,
      resendCode,
      signOut,
      clearExpiredMessage,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside <AuthProvider>.');
  }
  return ctx;
}
