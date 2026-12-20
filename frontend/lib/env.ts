import { z } from 'zod';

/** Public (browser-safe) configuration. Never put secrets in NEXT_PUBLIC_*. */
const schema = z.object({
  apiBaseUrl: z.string().url(),
  siteUrl: z.string().url(),
  useMocks: z.boolean(),
  cognitoRegion: z.string().min(1),
  cognitoUserPoolId: z.string().optional(),
  cognitoClientId: z.string().optional(),
});

export const env = schema.parse({
  apiBaseUrl: process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000',
  siteUrl: process.env.NEXT_PUBLIC_SITE_URL || 'http://localhost:3000',
  // Mocks can never be enabled in a production build.
  useMocks: process.env.NEXT_PUBLIC_USE_MOCKS === 'true' && process.env.NODE_ENV !== 'production',
  cognitoRegion: process.env.NEXT_PUBLIC_COGNITO_REGION || 'us-east-1',
  cognitoUserPoolId: process.env.NEXT_PUBLIC_COGNITO_USER_POOL_ID || undefined,
  cognitoClientId: process.env.NEXT_PUBLIC_COGNITO_CLIENT_ID || undefined,
});
