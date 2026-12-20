import type { ReactNode } from 'react';
import { AlertCircle, CheckCircle2, Clock, Info, Loader2, XCircle } from 'lucide-react';
import { formatStatusLabel } from '../../lib/validation';

export function BrandMark({ className = '' }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2.5 font-semibold tracking-tight text-[#171717] ${className}`}>
      <span
        aria-hidden="true"
        className="inline-flex h-7 w-7 items-center justify-center rounded-sm border border-[#171717] bg-[#171717] text-xs font-semibold text-[#F7F6F2]"
      >
        SV
      </span>
      <span className="text-[15px]">SkillVault</span>
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase();
  let classes = 'border-[#E4E2DC] bg-white text-[#525252]';
  let icon: ReactNode = <Clock className="h-3 w-3" aria-hidden="true" />;

  if (
    normalized === 'analyzed' ||
    normalized === 'succeeded' ||
    normalized === 'verified' ||
    normalized === 'graded' ||
    normalized === 'completed' ||
    normalized === 'assessment_verified' ||
    normalized === 'interview_verified' ||
    normalized === 'evidence_validated'
  ) {
    classes = 'border-[#166534]/25 bg-[#F0FDF4] text-[#166534]';
    icon = <CheckCircle2 className="h-3 w-3" aria-hidden="true" />;
  } else if (
    normalized === 'analyzing' ||
    normalized === 'running' ||
    normalized === 'in_progress' ||
    normalized === 'evaluating' ||
    normalized === 'retrying'
  ) {
    classes = 'border-[#2447D5]/30 bg-[#EEF2FF] text-[#2447D5]';
    icon = <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />;
  } else if (normalized === 'failed' || normalized === 'cancelled' || normalized === 'disputed' || normalized === 'expired') {
    classes = 'border-[#991B1B]/25 bg-[#FEF2F2] text-[#991B1B]';
    icon = <XCircle className="h-3 w-3" aria-hidden="true" />;
  } else if (normalized === 'provisional' || normalized === 'submitted' || normalized === 'pending' || normalized === 'queued') {
    classes = 'border-[#92400E]/25 bg-[#FFFBEB] text-[#78350F]';
    icon = <Clock className="h-3 w-3" aria-hidden="true" />;
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-sm border px-2 py-0.5 text-[11px] font-medium uppercase tracking-[0.06em] ${classes}`}
    >
      {icon}
      <span>{formatStatusLabel(status)}</span>
    </span>
  );
}

export function NoticeBanner({
  tone = 'info',
  title,
  children,
  action,
}: {
  tone?: 'info' | 'warning' | 'error' | 'success';
  title?: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  const styles = {
    info: 'border-[#2447D5]/25 bg-[#F4F6FC] text-[#171717]',
    warning: 'border-[#92400E]/30 bg-[#FFFBEB] text-[#78350F]',
    error: 'border-[#991B1B]/30 bg-[#FEF2F2] text-[#991B1B]',
    success: 'border-[#166534]/30 bg-[#F0FDF4] text-[#166534]',
  }[tone];

  const Icon = tone === 'error' ? AlertCircle : tone === 'success' ? CheckCircle2 : Info;

  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={`flex flex-col gap-3 rounded-sm border p-4 text-sm sm:flex-row sm:items-start sm:justify-between ${styles}`}
    >
      <div className="flex items-start gap-3">
        <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
        <div className="space-y-1">
          {title && <p className="font-medium">{title}</p>}
          <div className="leading-relaxed">{children}</div>
        </div>
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
  icon,
}: {
  title: string;
  description: string;
  action?: ReactNode;
  icon?: ReactNode;
}) {
  return (
    <div className="rounded-sm border border-[#E4E2DC] bg-white px-6 py-12 text-center">
      {icon && <div className="mx-auto mb-4 flex h-10 w-10 items-center justify-center rounded-sm border border-[#E4E2DC] bg-[#F7F6F2] text-[#525252]">{icon}</div>}
      <h3 className="text-base font-semibold text-[#171717]">{title}</h3>
      <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-[#525252]">{description}</p>
      {action && <div className="mt-6">{action}</div>}
    </div>
  );
}

export function PageHeader({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <header className="mb-8 flex flex-col gap-4 border-b border-[#E4E2DC] pb-6 sm:flex-row sm:items-end sm:justify-between">
      <div>
        {eyebrow && (
          <p className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#737373]">{eyebrow}</p>
        )}
        <h1 className="mt-1.5 text-2xl font-semibold tracking-tight text-[#171717] sm:text-3xl">{title}</h1>
        {description && <p className="mt-2 max-w-2xl text-sm leading-relaxed text-[#525252]">{description}</p>}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </header>
  );
}

export function LoadingLine({ label = 'Loading data…' }: { label?: string }) {
  return (
    <div className="flex items-center gap-2.5 py-8 text-sm text-[#525252]" role="status">
      <Loader2 className="h-4 w-4 animate-spin text-[#2447D5]" aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}
