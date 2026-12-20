'use client';
import { useEffect, useRef, useState } from 'react';
import { endpoints } from '@/lib/api/endpoints';
import { ApiError } from '@/lib/api/errors';
import { TERMINAL_JOB_STATES, type AnalysisStatus } from '@/lib/api/types';

export const BACKOFF_MS = [2000, 4000, 8000, 15000] as const;
export const nextDelay = (attempt: number) => BACKOFF_MS[Math.min(attempt, BACKOFF_MS.length - 1)]!;

/**
 * Polls GET /analysis/{job_id} with 2s → 4s → 8s → 15s (cap) backoff.
 * Pauses while the tab is hidden, resumes on visibility, stops on a terminal state or unmount.
 */
export function useJobPoll(jobId: string | null) {
  const [status, setStatus] = useState<AnalysisStatus | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [paused, setPaused] = useState(false);
  const attempt = useRef(0);

  useEffect(() => {
    if (!jobId) return;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let stopped = false;
    const controller = new AbortController();
    attempt.current = 0;
    setStatus(null);
    setError(null);

    const tick = async () => {
      if (stopped) return;
      if (document.visibilityState === 'hidden') { setPaused(true); return; }
      try {
        const s = await endpoints.analysisStatus(jobId, controller.signal);
        if (stopped) return;
        setStatus(s);
        setError(null);
        if (TERMINAL_JOB_STATES.has(String(s.status))) { stopped = true; return; }
      } catch (e) {
        if (stopped || controller.signal.aborted) return;
        setError(e instanceof ApiError ? e : new ApiError({ status: 0, code: 'UNKNOWN', message: 'Status check failed.' }));
        if (e instanceof ApiError && (e.status === 401 || e.status === 403 || e.status === 404)) { stopped = true; return; }
      }
      timer = setTimeout(tick, nextDelay(attempt.current++));
    };

    const onVisible = () => {
      if (document.visibilityState === 'visible' && !stopped) {
        setPaused(false);
        clearTimeout(timer);
        tick();
      }
    };
    document.addEventListener('visibilitychange', onVisible);
    tick();
    return () => { stopped = true; controller.abort(); clearTimeout(timer); document.removeEventListener('visibilitychange', onVisible); };
  }, [jobId]);

  const terminal = status ? TERMINAL_JOB_STATES.has(String(status.status)) : false;
  return { status, error, paused, terminal };
}
