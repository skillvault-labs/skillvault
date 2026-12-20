import { useState, type ReactNode } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  ClipboardCheck,
  FolderGit2,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareText,
  UserSquare2,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { BrandMark } from './ui';

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/repositories', label: 'Repositories', icon: FolderGit2 },
  { to: '/interviews', label: 'Project Defence', icon: MessageSquareText },
  { to: '/assessments', label: 'Assessments', icon: ClipboardCheck },
  { to: '/portfolio', label: 'Portfolio', icon: UserSquare2 },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { session, signOut } = useAuth();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  async function handleSignOut() {
    await signOut();
    navigate('/login');
  }

  return (
    <div className="min-h-screen bg-[#F7F6F2] text-[#171717] lg:flex">
      {/* Mobile Header */}
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-[#E4E2DC] bg-[#F7F6F2] px-4 lg:hidden">
        <Link to="/dashboard" aria-label="SkillVault Dashboard">
          <BrandMark />
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-expanded={mobileOpen}
          aria-controls="mobile-navigation"
          aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
          className="inline-flex h-9 w-9 items-center justify-center rounded-sm border border-[#E4E2DC] bg-white text-[#171717]"
        >
          {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
        </button>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <nav
          id="mobile-navigation"
          aria-label="Mobile navigation"
          className="fixed inset-x-0 top-14 bottom-0 z-20 flex flex-col justify-between border-t border-[#E4E2DC] bg-[#F7F6F2] p-4 lg:hidden"
        >
          <ul className="space-y-1">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <li key={to}>
                <NavLink
                  to={to}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-sm px-3 py-2.5 text-sm font-medium transition-colors ${
                      isActive
                        ? 'border border-[#E4E2DC] bg-white text-[#171717]'
                        : 'border border-transparent text-[#525252] hover:bg-white/60 hover:text-[#171717]'
                    }`
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{label}</span>
                </NavLink>
              </li>
            ))}
          </ul>

          <div className="border-t border-[#E4E2DC] pt-4">
            <p className="truncate text-xs text-[#737373]">{session?.email ?? 'Signed in'}</p>
            <button
              type="button"
              onClick={handleSignOut}
              className="mt-3 flex w-full items-center justify-center gap-2 rounded-sm border border-[#E4E2DC] bg-white px-3 py-2 text-sm font-medium text-[#171717] hover:border-[#171717]"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              <span>Sign out</span>
            </button>
          </div>
        </nav>
      )}

      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col justify-between border-r border-[#E4E2DC] bg-[#F7F6F2] p-6 lg:sticky lg:top-0 lg:flex lg:h-screen">
        <div>
          <Link to="/" className="inline-block">
            <BrandMark />
          </Link>
          <nav aria-label="Main navigation" className="mt-10">
            <ul className="space-y-1">
              {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
                <li key={to}>
                  <NavLink
                    to={to}
                    className={({ isActive }) =>
                      `flex items-center gap-3 rounded-sm px-3 py-2 text-sm font-medium transition-colors ${
                        isActive
                          ? 'border border-[#E4E2DC] bg-white text-[#171717]'
                          : 'border border-transparent text-[#525252] hover:bg-white/60 hover:text-[#171717]'
                      }`
                    }
                  >
                    <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>{label}</span>
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
        </div>

        <div className="border-t border-[#E4E2DC] pt-5">
          <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Account</p>
          <p className="mt-1 truncate text-sm font-medium text-[#171717]">
            {session?.email ?? 'Authenticated user'}
          </p>
          <button
            type="button"
            onClick={handleSignOut}
            className="mt-4 flex w-full items-center justify-center gap-2 rounded-sm border border-[#E4E2DC] bg-white px-3 py-2 text-sm font-medium text-[#171717] hover:border-[#171717]"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="min-w-0 flex-1 px-4 py-8 sm:px-8 lg:px-12 lg:py-10">
        <div className="mx-auto max-w-6xl">{children}</div>
      </main>
    </div>
  );
}
