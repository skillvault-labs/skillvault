import { ArrowUpRight } from 'lucide-react';
import { githubBlobUrl } from '@/lib/github/links';
import { cn } from '@/lib/utils';

/** `path:start–end` in mono, linked to the pinned commit on github.com when the link is safe. */
export function CodeReference({ path, start, end, owner, repo, sha, className }: { path: string; start?: number; end?: number; owner?: string | null; repo?: string | null; sha?: string | null; className?: string }) {
  const href = githubBlobUrl({ owner, repo, sha, path, start, end });
  const lines = start ? (end && end !== start ? `${start}–${end}` : `${start}`) : null;
  const content = (
    <>
      <span className="break-all">{path}</span>
      {lines && <span className="text-muted">:{lines}</span>}
    </>
  );
  if (!href) return <span className={cn('font-mono text-[0.8125rem]', className)}>{content}</span>;
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className={cn('group inline-flex items-baseline gap-1 font-mono text-[0.8125rem] text-ink underline decoration-rule decoration-1 underline-offset-[3px] hover:decoration-accent', className)}>
      {content}
      <ArrowUpRight aria-hidden className="h-3 w-3 shrink-0 self-center text-muted group-hover:text-accent" />
      <span className="sr-only">(opens GitHub in a new tab)</span>
    </a>
  );
}
