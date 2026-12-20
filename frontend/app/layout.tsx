import type { Metadata, Viewport } from 'next';
import type { ReactNode } from 'react';
import './globals.css';
import { sans, serif, mono } from './fonts';
import { Providers } from './providers';
import { MockBanner } from '@/components/shared/MockBanner';
import { env } from '@/lib/env';

export const metadata: Metadata = {
  metadataBase: new URL(env.siteUrl),
  title: { default: 'SkillVault: Prove what you know', template: '%s · SkillVault' },
  description: 'SkillVault turns real GitHub repositories into evidence-backed skill records, checked by interview and practical assessment.',
};

export const viewport: Viewport = { themeColor: '#F7F6F2' };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${sans.variable} ${serif.variable} ${mono.variable}`}>
      <body className="min-h-screen bg-bg text-ink">
        <a href="#main" className="sr-only z-50 bg-accent px-3 py-2 text-accent-ink focus:not-sr-only focus:fixed focus:left-3 focus:top-3">
          Skip to content
        </a>
        <MockBanner />
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
