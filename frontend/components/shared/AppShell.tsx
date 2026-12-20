'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useState, type ReactNode } from 'react';
import { Menu, X } from 'lucide-react';
import { Wordmark } from './Wordmark';
import { Button } from './Button';
import { useMe, signOut } from '@/lib/hooks/useMe';
import { cn } from '@/lib/utils';

const NAV = [
  { href: '/dashboard', label: 'Record' },
  { href: '/repositories', label: 'Repositories' },
  { href: '/skills', label: 'Competencies' },
  { href: '/skill-dna', label: 'Skill DNA' },
  { href: '/verification', label: 'Verification' },
  { href: '/settings/portfolio', label: 'Public portfolio' },
  { href: '/career', label: 'Career' },
];

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const me = useMe();
  const [open, setOpen] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const isAdmin = me.data?.roles?.includes('admin');
  const items = isAdmin ? [...NAV, { href: '/admin', label: 'Admin' }] : NAV;
  const name = me.data?.user.display_name || me.data?.user.email || null;

  const nav = (
    <nav aria-label="Primary">
      <ul className="flex flex-col">
        {items.map((n) => {
          const active = pathname === n.href || pathname.startsWith(n.href + '/');
          return (
            <li key={n.href}>
              <Link href={n.href} onClick={() => setOpen(false)} aria-current={active ? 'page' : undefined}
                className={cn('flex min-h-[2.5rem] items-center border-l-2 pl-3 text-[0.9375rem] hover:text-accent', active ? 'border-accent font-medium text-ink' : 'border-transparent text-muted')}>
                {n.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );

  const account = (
    <div className="space-y-3 border-t border-rule pt-4 text-sm">
      <p className="truncate" title={name ?? undefined}>{me.isLoading ? <span className="text-muted">Loading account…</span> : name ?? <span className="text-muted">Account</span>}</p>
      <div className="flex flex-col items-start gap-1">
        <Link href="/settings/profile" className="link text-sm" onClick={() => setOpen(false)}>Profile settings</Link>
        <Button variant="link" className="text-sm" pending={leaving} pendingLabel="Signing out…" onClick={async () => { setLeaving(true); await signOut(); }}>Sign out</Button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[15rem_minmax(0,1fr)]">
      <aside className="no-print hidden border-r border-rule lg:block">
        <div className="sticky top-0 flex h-screen flex-col justify-between px-6 py-8">
          <div className="space-y-10"><Wordmark href="/dashboard" />{nav}</div>
          {account}
        </div>
      </aside>
      <div className="no-print flex items-center justify-between border-b border-rule px-5 py-3 lg:hidden">
        <Wordmark href="/dashboard" />
        <Button variant="ghost" size="sm" aria-expanded={open} aria-controls="mobile-nav" onClick={() => setOpen((o) => !o)}>
          {open ? <X aria-hidden className="h-4 w-4" /> : <Menu aria-hidden className="h-4 w-4" />} Menu
        </Button>
      </div>
      {open && <div id="mobile-nav" className="no-print space-y-6 border-b border-ink bg-bg px-5 py-5 lg:hidden">{nav}{account}</div>}
      <main id="main" tabIndex={-1} className="min-w-0 pb-24 focus:outline-none">{children}</main>
    </div>
  );
}
