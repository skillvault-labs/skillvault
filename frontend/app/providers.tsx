'use client';
import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useState, type ReactNode } from 'react';
import { ToastProvider } from '@/components/shared/Toast';
import { ApiError } from '@/lib/api/errors';

/** A 401 that survived the client's refresh attempt means the session is gone: go to sign-in. */
function onAuthFailure(e: unknown) {
  if (!(e instanceof ApiError) || e.status !== 401 || typeof window === 'undefined') return;
  const here = window.location.pathname + window.location.search;
  if (window.location.pathname.startsWith('/login')) return;
  window.location.assign(`/login?next=${encodeURIComponent(here)}&reason=expired`);
}

export function Providers({ children }: { children: ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        queryCache: new QueryCache({ onError: onAuthFailure }),
        mutationCache: new MutationCache({ onError: onAuthFailure }),
        defaultOptions: {
          // The API client already retries GETs; avoid compounding retries here.
          queries: { retry: false, refetchOnWindowFocus: false, staleTime: 15_000 },
          mutations: { retry: false },
        },
      }),
  );
  return (
    <QueryClientProvider client={client}>
      <ToastProvider>{children}</ToastProvider>
    </QueryClientProvider>
  );
}
