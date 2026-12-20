import { cn, humanize } from '@/lib/utils';

type Tone = 'neutral' | 'progress' | 'success' | 'warning' | 'error' | 'accent';

const TONE: Record<string, Tone> = {
  queued: 'neutral', pending: 'neutral', created: 'neutral', draft: 'neutral',
  running: 'progress', retrying: 'progress', analyzing: 'progress', in_progress: 'progress', evaluating: 'progress', submitted: 'progress',
  succeeded: 'success', analyzed: 'success', completed: 'success', graded: 'success',
  failed: 'error', disputed: 'error',
  cancelled: 'neutral', abandoned: 'neutral', expired: 'neutral',
  provisional: 'warning', insufficient_evidence: 'warning',
  verified: 'accent', evidence_validated: 'success', assessment_verified: 'accent', interview_verified: 'accent',
};

const LABEL: Record<string, string> = {
  insufficient_evidence: 'Insufficient evidence',
  evidence_validated: 'Evidence validated',
  assessment_verified: 'Verified by assessment',
  interview_verified: 'Verified by interview',
  'commit-verified': 'Commit-verified',
};

const DOT: Record<Tone, string> = {
  neutral: 'border border-muted bg-transparent',
  progress: 'bg-accent animate-pulse',
  success: 'bg-success',
  warning: 'bg-warning',
  error: 'bg-error',
  accent: 'bg-accent',
};
const TEXT: Record<Tone, string> = { neutral: 'text-muted', progress: 'text-accent', success: 'text-success', warning: 'text-warning', error: 'text-error', accent: 'text-accent' };

/** Text-first status: a small square marker plus a word. Colour is never the only signal. */
export function StatusIndicator({ status, className, label }: { status: string | null | undefined; className?: string; label?: string }) {
  const key = String(status ?? 'unknown');
  const tone = TONE[key] ?? 'neutral';
  return (
    <span className={cn('inline-flex items-center gap-2 whitespace-nowrap text-sm', TEXT[tone], className)}>
      <span aria-hidden className={cn('inline-block h-2 w-2 shrink-0 rounded-[1px]', DOT[tone])} />
      {label ?? LABEL[key] ?? humanize(key)}
    </span>
  );
}

export function attributionLabel(a: string | null | undefined) {
  switch (a) {
    case 'known': return 'Individual (author known)';
    case 'commit-verified': return 'Individual (commit-verified)';
    case 'individual': return 'Individual';
    case 'team': return 'Repository / team';
    case 'provisional': return 'Repository-level (provisional)';
    default: return 'Unknown';
  }
}
