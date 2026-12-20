import { useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { BrandMark, NoticeBanner } from '../components/ui';
import { validateEmail } from '../lib/validation';

export function ConfirmEmailPage() {
  const { confirmSignUp, resendCode, isLoading } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const initialEmail = (location.state as { email?: string } | null)?.email ?? '';

  const [email, setEmail] = useState(initialEmail);
  const [code, setCode] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setMessage(null);

    const emailErr = validateEmail(email);
    if (emailErr) {
      setError(emailErr);
      return;
    }
    if (!code.trim()) {
      setError('Enter the verification code sent to your email.');
      return;
    }

    try {
      await confirmSignUp(email, code);
      navigate('/login', { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to verify email code.');
    }
  }

  async function handleResend() {
    setError(null);
    setMessage(null);
    const emailErr = validateEmail(email);
    if (emailErr) {
      setError(emailErr);
      return;
    }
    try {
      await resendCode(email);
      setMessage('A new verification code has been requested.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to resend code.');
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#F7F6F2] text-[#171717]">
      <header className="border-b border-[#E4E2DC] px-6 py-4">
        <Link to="/" aria-label="SkillVault Home">
          <BrandMark />
        </Link>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="w-full max-w-md rounded-sm border border-[#E4E2DC] bg-white p-8">
          <p className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#737373]">Verification</p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight">Confirm your email</h1>
          <p className="mt-2 text-sm text-[#525252]">
            Enter the confirmation code sent by AWS Cognito to finish setting up your account.
          </p>

          <div className="mt-6 space-y-3">
            {error && <NoticeBanner tone="error">{error}</NoticeBanner>}
            {message && <NoticeBanner tone="success">{message}</NoticeBanner>}
          </div>

          <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-5">
            <div>
              <label htmlFor="confirm-email" className="block text-sm font-medium">Email address</label>
              <input
                id="confirm-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                className="mt-1.5 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2.5 text-sm focus:border-[#2447D5] focus:bg-white"
              />
            </div>

            <div>
              <label htmlFor="confirm-code" className="block text-sm font-medium">Confirmation code</label>
              <input
                id="confirm-code"
                type="text"
                inputMode="numeric"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                required
                className="mt-1.5 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2.5 font-mono text-sm focus:border-[#2447D5] focus:bg-white"
                placeholder="123456"
              />
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="w-full rounded-sm bg-[#2447D5] px-4 py-2.5 text-sm font-medium text-white hover:bg-[#1C39B0] disabled:opacity-50"
            >
              {isLoading ? 'Confirming…' : 'Confirm email'}
            </button>
          </form>

          <div className="mt-5 flex items-center justify-between border-t border-[#E4E2DC] pt-5 text-sm">
            <button type="button" onClick={handleResend} className="font-medium text-[#2447D5] hover:underline">
              Resend code
            </button>
            <Link to="/login" className="text-[#525252] hover:text-[#171717]">
              Back to sign in
            </Link>
          </div>
        </div>
      </main>
    </div>
  );
}
