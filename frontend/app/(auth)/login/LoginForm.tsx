'use client';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { useState, type FormEvent } from 'react';
import { Button, FormField, Input } from '@/components/shared';
import { authPost, safeNext } from '@/lib/auth/client';
import { errorMessage } from '@/lib/api/errors';

export function LoginForm() {
  const params = useSearchParams();
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const reason = params.get('reason');

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setPending(true);
    try {
      await authPost('login', { email: email.trim(), password });
      router.replace(safeNext(params.get('next')));
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
      setPending(false);
    }
  }

  return (
    <>
      <h1 className="font-serif text-5xl">Sign in</h1>
      {reason === 'expired' && <p role="status" className="mt-4 border-l-2 border-warning pl-3 text-sm text-warning">Your session ended. Sign in to continue.</p>}
      {reason === 'signed-out' && <p role="status" className="mt-4 text-sm text-muted">You are signed out.</p>}
      {reason === 'confirmed' && <p role="status" className="mt-4 border-l-2 border-success pl-3 text-sm text-success">Email confirmed. Sign in with your new account.</p>}
      <form onSubmit={submit} noValidate className="mt-8 space-y-5 border-t border-ink pt-6">
        <FormField label="Email">
          <Input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </FormField>
        <FormField label="Password">
          <Input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </FormField>
        {error && <p role="alert" className="border-l-2 border-error pl-3 text-sm text-error">{error}</p>}
        <Button type="submit" size="lg" className="w-full" pending={pending} pendingLabel="Signing in…" disabled={!email || !password}>Sign in</Button>
      </form>
      <p className="mt-6 text-sm text-muted">No account? <Link className="link" href="/register">Create one</Link></p>
    </>
  );
}
