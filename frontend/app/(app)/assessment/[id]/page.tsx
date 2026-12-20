'use client';
import Link from 'next/link';
import { use } from 'react';
import { useQuery } from '@tanstack/react-query';
import { ErrorState, PageHeader, SkeletonRows, StatusIndicator } from '@/components/shared';
import { PracticalAssessment } from '@/components/verification/PracticalAssessment';
import { VerificationFeedback } from '@/components/verification/VerificationFeedback';
import { endpoints } from '@/lib/api/endpoints';
import { assessmentResult, assessmentToQuestion, submitAssessmentAnswer } from '@/lib/verification/adapters';

export default function AssessmentPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const q = useQuery({ queryKey: ['assessments', id], queryFn: () => endpoints.assessment(id) });
  const a = q.data;
  const result = a ? assessmentResult(a) : null;

  return (
    <div className="page">
      <PageHeader eyebrow={<Link href="/verification" className="hover:text-accent">Verification</Link>} title={a ? `Practical assessment: ${a.skill_name}` : 'Practical assessment'} />
      <p className="mt-6 max-w-3xl border-l-2 border-warning pl-3 text-sm">
        <strong>AI static evaluation, not code execution.</strong> Your submission is read and scored against a rubric by an AI model. It is never run, so no test results are produced. Scores can be wrong; flagged submissions go to human review.
      </p>
      {a && (
        <dl className="mt-6 flex flex-wrap gap-x-10 gap-y-3 text-sm">
          <div><dt className="eyebrow">Status</dt><dd className="mt-1"><StatusIndicator status={a.status} /></dd></div>
          <div><dt className="eyebrow">Difficulty</dt><dd className="mt-1">{a.difficulty ?? '—'}</dd></div>
          {a.language && <div><dt className="eyebrow">Language</dt><dd className="mt-1 font-mono">{a.language}</dd></div>}
        </dl>
      )}
      <div className="mt-10 border-t border-ink pt-8">
        {q.isLoading ? <SkeletonRows rows={5} label="Loading assessment" /> : q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : a!.status === 'in_progress' || a!.status === 'draft' ? (
          <PracticalAssessment assessment={assessmentToQuestion(a!)} onSubmit={(assessmentId, answer) => submitAssessmentAnswer(assessmentId, answer)} />
        ) : result ? (
          <VerificationFeedback result={result} />
        ) : (
          <p role="status" aria-live="polite" className="text-sm">Submitted. Evaluation is <StatusIndicator status={a!.status} className="align-middle" />. Reload later to see feedback.</p>
        )}
      </div>
    </div>
  );
}
