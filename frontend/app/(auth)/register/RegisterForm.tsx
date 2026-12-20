'use client';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState, type FormEvent } from 'react';
import { Button, FormField, Input } from '@/components/shared';
import { authPost } from '@/lib/auth/client';
import { errorMessage } from '@/lib/api/errors';

type Step = 'details' | 'confirm';

export function RegisterForm() {
  const router = useRouter();
  const [step, setStep] = useState<Step>('details');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [code, setCode] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function register(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (password.length < 8) return setError('Use at least 8 characters for your password.');
    setPending(true);
    try {
      const r = await authPost<{ ok: boolean; confirmationRequired: boolean }>('register', { name: name.trim(), email: email.trim(), password });
      if (r.confirmationRequired) {
        setStep('confirm');
        setInfo(`We sent a confirmation code to ${email.trim()}.`);
      } else {
        // Local dev auth: no email confirmation step exists, so sign straight in.
        await authPost('login', { email: email.trim(), password });
        router.replace('/onboarding');
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setPending(false);
    }
  }

  async function confirm(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setPending(true);
    try {
      await authPost('confirm', { email: email.trim(), code: code.trim() });
      await authPost('login', { email: email.trim(), password }).then(
        () => router.replace('/onboarding'),
        () => router.replace('/login?reason=confirmed'),
      );
    } catch (err) {
      setError(errorMessage(err));
      setPending(false);
    }
  }

  async function resend() {
    setError(null);
    try {
      await authPost('resend', { email: email.trim() });
      setInfo('A new code is on its way.');
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <>
      <h1 className="font-serif text-5xl">{step === 'details' ? 'Create your record' : 'Confirm your email'}</h1>
      <p className="mt-3 text-muted">{step === 'details' ? 'Your record is built from code you have written, then checked by interview and practical assessment.' : 'Enter the code from the email to finish creating your account.'}</p>

      {step === 'details' ? (
        <form onSubmit={register} noValidate className="mt-8 space-y-5 border-t border-ink pt-6">
          <FormField label="Full name"><Input autoComplete="name" required value={name} onChange={(e) => setName(e.target.value)} /></FormField>
          <FormField label="Email"><Input type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></FormField>
          <FormField label="Password" hint="At least 8 characters.">
            <Input type="password" autoComplete="new-password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} />
          </FormField>
          {error && <p role="alert" className="border-l-2 border-error pl-3 text-sm text-error">{error}</p>}
          <Button type="submit" size="lg" className="w-full" pending={pending} pendingLabel="Creating account…" disabled={!name || !email || !password}>Create account</Button>
        </form>
      ) : (
        <form onSubmit={confirm} noValidate className="mt-8 space-y-5 border-t border-ink pt-6">
          {info && <p role="status" className="text-sm">{info}</p>}
          <FormField label="Confirmation code">
            <Input inputMode="numeric" autoComplete="one-time-code" required value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 8))} className="font-mono tracking-[0.3em]" />
          </FormField>
          {error && <p role="alert" className="border-l-2 border-error pl-3 text-sm text-error">{error}</p>}
          <Button type="submit" size="lg" className="w-full" pending={pending} pendingLabel="Confirming…" disabled={code.length < 4}>Confirm and continue</Button>
          <div className="flex justify-between text-sm">
            <Button variant="link" onClick={resend}>Resend code</Button>
            <Button variant="link" onClick={() => { setStep('details'); setError(null); }}>Change email</Button>
          </div>
        </form>
      )}
      <p className="mt-6 text-sm text-muted">Already have an account? <Link className="link" href="/login">Sign in</Link></p>
    </>
  );
}
