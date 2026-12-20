import Link from 'next/link';
import { Wordmark } from '@/components/shared/Wordmark';

export default function NotFound() {
  return (
    <main id="main" className="page py-10">
      <Wordmark />
      <div className="mt-24 max-w-xl border-t border-ink pt-6">
        <p className="eyebrow">404</p>
        <h1 className="mt-3 font-serif text-5xl">Nothing at this address.</h1>
        <p className="mt-4 text-muted">The page may have moved, or a portfolio may have been unpublished by its owner.</p>
        <Link href="/" className="link mt-6 inline-block">Return to SkillVault</Link>
      </div>
    </main>
  );
}
