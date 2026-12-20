'use client';
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { Button, StatusIndicator, useToast } from '@/components/shared';
import { endpoints, qk } from '@/lib/api/endpoints';
import { errorMessage } from '@/lib/api/errors';
import { useJobPoll } from '@/lib/hooks/useJobPoll';
import { humanize } from '@/lib/utils';

export function AnalysisProgress({ jobId, onDone }: { jobId: string; onDone?: () => void }) {
  const toast = useToast();
  const qc = useQueryClient();
  const { status, error, paused, terminal } = useJobPoll(jobId);
  const [retryJobId, setRetryJobId] = useState<string | null>(null);
  const retry = useMutation({
    mutationFn: () => endpoints.retryJob(jobId),
    onSuccess: (j) => { setRetryJobId(j.job_id + ':' + Date.now()); toast('Analysis queued again.', 'success'); qc.invalidateQueries({ queryKey: qk.repositories }); },
  });
  useEffect(() => { if (terminal) onDone?.(); }, [terminal, onDone]);
  if (retryJobId) return <AnalysisProgress key={retryJobId} jobId={retryJobId.split(':')[0]!} onDone={onDone} />;

  const s = String(status?.status ?? 'queued');
  return (
    <div className="border border-rule bg-surface p-5">
      <p className="eyebrow">Analysis job <span className="font-mono normal-case">{jobId.slice(0, 8)}</span></p>
      <div aria-live="polite" aria-atomic="true" className="mt-3 space-y-1">
        <StatusIndicator status={s} />
        <p className="text-sm text-muted">
          {s === 'queued' && 'Waiting for a worker.'}
          {(s === 'running' || s === 'retrying') && 'Reading the repository and extracting evidence.'}
          {s === 'succeeded' && `Done. ${status?.completed_competencies ?? 0} competencies extracted.`}
          {s === 'failed' && (status?.error ? `Failed: ${status.error}` : 'The analysis failed.')}
          {s === 'cancelled' && 'The analysis was cancelled.'}
          {paused && !terminal && ' Paused while this tab is hidden.'}
        </p>
      </div>
      {error && !terminal && <p role="alert" className="mt-2 text-sm text-error">Status check failed: {error.message}. Retrying automatically.</p>}
      <div className="mt-4 flex gap-3">
        {(s === 'failed' || s === 'cancelled') && <Button size="sm" onClick={() => retry.mutate()} pending={retry.isPending} pendingLabel="Retrying…">Retry analysis</Button>}
        {s === 'succeeded' && status?.repository_id && <Button size="sm" variant="secondary" asChild><Link href={`/repositories/${encodeURIComponent(status.repository_id)}`}>View evidence</Link></Button>}
      </div>
      {retry.isError && <p role="alert" className="mt-2 text-sm text-error">{errorMessage(retry.error)}</p>}
      <p className="sr-only">Last checked status: {humanize(s)}</p>
    </div>
  );
}
