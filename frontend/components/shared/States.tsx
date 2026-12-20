import type { ReactNode } from 'react';
import { cn } from '@/lib/utils';
import { ApiError } from '@/lib/api/errors';
import { Button } from './Button';

export function EmptyState({ title, children, action, className }: { title: string; children?: ReactNode; action?: ReactNode; className?: string }) {
  return (
    <div className={cn('border-t border-rule py-10', className)}>
      <p className="text-base font-medium">{title}</p>
      {children && <div className="mt-2 max-w-xl text-sm text-muted">{children}</div>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

/** Error with a concrete recovery action. Shows the request ID so support can trace it. */
export function ErrorState({ error, onRetry, title, className, action }: { error: unknown; onRetry?: () => void; title?: string; className?: string; action?: ReactNode }) {
  const e = error instanceof ApiError ? error : null;
  const heading = title ?? (e?.isForbidden ? 'You do not have access to this' : e?.isNotFound ? 'Not found' : e?.isNetwork ? 'Could not reach SkillVault' : 'This could not be loaded');
  const message = error instanceof Error ? error.message : 'Something went wrong.';
  return (
    <div role="alert" className={cn('border-l-2 border-error bg-surface py-4 pl-4 pr-4', className)}>
      <p className="font-medium text-error">{heading}</p>
      <p className="mt-1 text-sm">{message}</p>
      {e?.requestId && <p className="mt-1 font-mono text-2xs text-muted">Request {e.requestId}</p>}
      <div className="mt-3 flex gap-3">
        {onRetry && !e?.isForbidden && <Button size="sm" variant="secondary" onClick={onRetry}>Try again</Button>}
        {action}
      </div>
    </div>
  );
}

export function Skeleton({ className, label = 'Loading' }: { className?: string; label?: string }) {
  return <div role="status" aria-label={label} className={cn('animate-pulse rounded-sm bg-rule/60', className)} />;
}

export function SkeletonRows({ rows = 4, label = 'Loading' }: { rows?: number; label?: string }) {
  return (
    <div role="status" aria-label={label} className="space-y-3 border-t border-rule pt-4">
      {Array.from({ length: rows }, (_, i) => <div key={i} aria-hidden className="h-5 animate-pulse rounded-sm bg-rule/60" style={{ width: `${90 - i * 12}%` }} />)}
    </div>
  );
}
