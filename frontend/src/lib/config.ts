export interface AppConfig {
  apiBaseUrl: string;
  apiTimeoutMs: number;
  cognitoRegion: string;
  cognitoUserPoolId: string;
  cognitoClientId: string;
  isCognitoConfigured: boolean;
}

export function getAppConfig(): AppConfig {
  const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000').replace(/\/+$/, '');
  const timeoutRaw = Number(import.meta.env.VITE_API_TIMEOUT_MS ?? 15000);
  const apiTimeoutMs = Number.isFinite(timeoutRaw) && timeoutRaw >= 1000 ? timeoutRaw : 15000;
  const cognitoRegion = (import.meta.env.VITE_COGNITO_REGION ?? 'us-east-1').trim();
  const cognitoUserPoolId = (import.meta.env.VITE_COGNITO_USER_POOL_ID ?? '').trim();
  const cognitoClientId = (import.meta.env.VITE_COGNITO_USER_POOL_CLIENT_ID ?? '').trim();

  return {
    apiBaseUrl,
    apiTimeoutMs,
    cognitoRegion,
    cognitoUserPoolId,
    cognitoClientId,
    isCognitoConfigured: Boolean(cognitoRegion && cognitoClientId),
  };
}
