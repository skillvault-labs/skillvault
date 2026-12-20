import { env } from '@/lib/env';

/** Always visible when mocks are on. Mocks can never be enabled in production builds (see lib/env.ts). */
export function MockBanner() {
  if (!env.useMocks) return null;
  return (
    <div role="note" className="no-print border-b border-warning bg-[#f5efdf] px-4 py-1.5 text-center text-sm text-warning">
      <strong>Mock data.</strong> NEXT_PUBLIC_USE_MOCKS=true. Responses come from local fixtures, not the SkillVault API.
    </div>
  );
}
