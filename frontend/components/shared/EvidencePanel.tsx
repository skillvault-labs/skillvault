'use client';
import { useId, useState } from 'react';
import type { Evidence } from '@/lib/api/types';
import { CodeReference } from './CodeReference';
import { attributionLabel } from './Status';
import { cn } from '@/lib/utils';

/** Expandable list of code evidence. Repo/AI text is rendered as escaped React text, never HTML. */
export function EvidencePanel({ title, evidence, owner, repo, sha, defaultOpen = false, className }: { title: string; evidence: Evidence[]; owner?: string | null; repo?: string | null; sha?: string | null; defaultOpen?: boolean; className?: string }) {
  const [open, setOpen] = useState(defaultOpen);
  const id = useId();
  return (
    <div className={cn('border-t border-rule', className)}>
      <button type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen((o) => !o)} className="flex min-h-[2.75rem] w-full items-center justify-between gap-4 py-2 text-left text-sm hover:text-accent">
        <span className="font-medium">{title}</span>
        <span className="num text-muted">{evidence.length} reference{evidence.length === 1 ? '' : 's'} <span aria-hidden>{open ? '−' : '+'}</span></span>
      </button>
      <div id={id} hidden={!open}>
        {evidence.length === 0 ? (
          <p className="pb-4 text-sm text-muted">No file-level evidence was returned for this item.</p>
        ) : (
          <ol className="pb-4">
            {evidence.map((e, i) => (
              <li key={`${e.file_path}:${e.start_line}:${i}`} className="grid gap-1 border-t border-rule/70 py-3 first:border-t-0 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)_auto] md:gap-6">
                <CodeReference path={e.file_path} start={e.start_line} end={e.end_line} owner={owner} repo={repo} sha={e.commit_sha ?? sha} />
                <p className="text-sm">{e.description}</p>
                <p className="text-2xs uppercase text-muted md:text-right">{attributionLabel(e.attribution_status)}</p>
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}
