import type { ReactNode } from 'react';
import { Wordmark } from '@/components/shared/Wordmark';

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="page min-h-screen py-8">
      <Wordmark />
      <main id="main" className="grid-12 mt-16 md:mt-24">
        <div className="col-span-4 md:col-span-5 md:col-start-2 lg:col-span-5 lg:col-start-4">{children}</div>
      </main>
    </div>
  );
}
