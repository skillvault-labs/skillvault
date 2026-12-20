import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Eye, EyeOff } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { BrandMark, NoticeBanner } from '../components/ui';
import { validateEmail, validatePassword } from '../lib/validation';

export function RegisterPage() {
  const { signUp, isLoading, isCognitoConfigured } = useAuth();
  const navigate = useNavigate();

  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);

    if (!displayName.trim()) {
      setError('Display name is required.');
      return;
    }
    const emailErr = validateEmail(email);
    if (emailErr) {
      setError(emailErr);
      return;
    }
    const passwordErr = validatePassword(password);
    if (passwordErr) {
      setError(passwordErr);
      return;
    }

    try {
      const result = await signUp(email, password, displayName);
      if (result.userConfirmed) {
        navigate('/login');
      } else {
        navigate('/confirm-email', { state: { email: email.trim() } });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to create account.');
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
          <p className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#737373]">Registration</p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight">Create your account</h1>
          <p className="mt-2 text-sm text-[#525252]">
            Start with verified repository evidence and build an auditable engineering portfolio.
          </p>

          <div className="mt-6 space-y-3">
            {!isCognitoConfigured && (
              <NoticeBanner tone="info" title="Cognito configuration required">
                Set <code>VITE_COGNITO_REGION</code> and <code>VITE_COGNITO_USER_POOL_CLIENT_ID</code> to enable registration.
              </NoticeBanner>
            )}
            {error && <NoticeBanner tone="error">{error}</NoticeBanner>}
          </div>

          <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-5">
            <div>
              <label htmlFor="register-name" className="block text-sm font-medium text-[#171717]">
                Full name
              </label>
              <input
                id="register-name"
                type="text"
                autoComplete="name"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                required
                className="mt-1.5 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2.5 text-sm text-[#171717] focus:border-[#2447D5] focus:bg-white"
              />
            </div>

            <div>
              <label htmlFor="register-email" className="block text-sm font-medium text-[#171717]">
                Email address
              </label>
              <input
                id="register-email"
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
              <label htmlFor="register-password" className="block text-sm font-medium text-[#171717]">
                Password
              </label>
              <div className="relative mt-1.5">
                <input
                  id="register-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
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
              <p className="mt-1.5 text-xs text-[#737373]">
                Minimum 8 characters with uppercase, lowercase, and a number.
              </p>
            </div>

            <button
              type="submit"
              disabled={isLoading}
              className="w-full rounded-sm bg-[#2447D5] px-4 py-2.5 text-sm font-medium text-white hover:bg-[#1C39B0] disabled:opacity-50"
            >
              {isLoading ? 'Creating account…' : 'Create account'}
            </button>
          </form>

          <p className="mt-6 border-t border-[#E4E2DC] pt-5 text-sm text-[#525252]">
            Already have an account?{' '}
            <Link to="/login" className="font-medium text-[#2447D5] hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
