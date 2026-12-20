import { useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Eye, EyeOff } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { BrandMark, NoticeBanner } from '../components/ui';
import { validateEmail } from '../lib/validation';
import { CognitoError } from '../lib/cognito';

export function LoginPage() {
  const { signIn, isLoading, isCognitoConfigured, sessionExpiredMessage, clearExpiredMessage } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname ?? '/dashboard';

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    clearExpiredMessage();

    const emailErr = validateEmail(email);
    if (emailErr) {
      setError(emailErr);
      return;
    }
    if (!password) {
      setError('Password is required.');
      return;
    }

    try {
      await signIn(email, password);
      navigate(from, { replace: true });
    } catch (err) {
      if (err instanceof CognitoError && err.code === 'UserNotConfirmedException') {
        navigate('/confirm-email', { state: { email: email.trim() } });
        return;
      }
      setError(err instanceof Error ? err.message : 'Unable to sign in. Please try again.');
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
          <p className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#737373]">Authentication</p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight">Sign in to SkillVault</h1>
          <p className="mt-2 text-sm text-[#525252]">
            Authenticate with your AWS Cognito account to manage repositories and verification evidence.
          </p>

          <div className="mt-6 space-y-3">
            {sessionExpiredMessage && (
              <NoticeBanner tone="warning">{sessionExpiredMessage}</NoticeBanner>
            )}
            {!isCognitoConfigured && (
              <NoticeBanner tone="info" title="Cognito configuration required">
                Set <code>VITE_COGNITO_REGION</code> and <code>VITE_COGNITO_USER_POOL_CLIENT_ID</code> in your environment to enable sign-in.
              </NoticeBanner>
            )}
            {error && <NoticeBanner tone="error">{error}</NoticeBanner>}
          </div>

          <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-5">
            <div>
              <label htmlFor="login-email" className="block text-sm font-medium text-[#171717]">
                Email address
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                className="mt-1.5 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2.5 text-sm text-[#171717] focus:border-[#2447D5] focus:bg-white"
                placeholder="you@example.com"
              />
            </div>

            <div>
              <label htmlFor="login-password" className="block text-sm font-medium text-[#171717]">
                Password
              </label>
              <div className="relative mt-1.5">
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  className="w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2.5 pr-10 text-sm text-[#171717] focus:border-[#2447D5] focus:bg-white"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute inset-y-0 right-0 flex items-center px-3 text-[#737373] hover:text-[#171717]"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="w-full rounded-sm bg-[#2447D5] px-4 py-2.5 text-sm font-medium text-white hover:bg-[#1C39B0] disabled:opacity-50"
            >
              {isLoading ? 'Signing in…' : 'Sign in'}
            </button>
          </form>

          <p className="mt-6 border-t border-[#E4E2DC] pt-5 text-sm text-[#525252]">
            New to SkillVault?{' '}
            <Link to="/register" className="font-medium text-[#2447D5] hover:underline">
              Create an account
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
