'use client';
import { useQuery } from '@tanstack/react-query';
import { endpoints, qk } from '@/lib/api/endpoints';

export function useMe() {
  return useQuery({ queryKey: qk.me, queryFn: endpoints.me, staleTime: 60_000 });
}

export async function signOut() {
  await fetch('/bff/auth/logout', { method: 'POST', credentials: 'same-origin' }).catch(() => undefined);
  window.location.assign('/login?reason=signed-out');
}
