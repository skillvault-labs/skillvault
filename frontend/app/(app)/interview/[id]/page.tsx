'use client';
import Link from 'next/link';
import { use } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Button, EmptyState, ErrorState, PageHeader, SkeletonRows, StatusIndicator } from '@/components/shared';
import { InterviewWorkspace } from '@/components/verification/InterviewWorkspace';
import { endpoints } from '@/lib/api/endpoints';
import { submitInterviewAnswer, turnToQuestion } from '@/lib/verification/adapters';

export default function InterviewPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const q = useQuery({ queryKey: ['interviews', id], queryFn: () => endpoints.interview(id) });
  const s = q.data;
  const current = s?.turns?.find((t) => !t.answer);
  const answered = s?.turns?.filter((t) => t.answer).length ?? 0;

  return (
    <div className="page">
      <PageHeader eyebrow={<Link href="/verification" className="hover:text-accent">Verification</Link>} title="Project defence interview"
        description="Questions are generated from your repository evidence. Answers are evaluated by AI for technical substance; no code is executed." />
      {s && (
        <dl className="mt-6 flex flex-wrap gap-x-10 gap-y-3 text-sm">
          <div><dt className="eyebrow">Status</dt><dd className="mt-1"><StatusIndicator status={s.status} /></dd></div>
          <div><dt className="eyebrow">Progress</dt><dd className="num mt-1">{answered} of {s.turns?.length ?? 0} answered</dd></div>
          <div><dt className="eyebrow">Evaluation</dt><dd className="mt-1">AI evaluation of written answers</dd></div>
        </dl>
      )}
      <div className="mt-10 border-t border-ink pt-8">
        {q.isLoading ? <SkeletonRows rows={5} label="Loading interview" /> : q.isError ? <ErrorState error={q.error} onRetry={() => q.refetch()} /> : !current ? (
          <EmptyState title={s?.status === 'completed' ? 'Interview complete' : 'No open question'} action={<Button variant="secondary" asChild><Link href="/dashboard">Back to your record</Link></Button>}>
            {s?.summary ?? 'There is no unanswered question in this session. Results appear on your record once evaluation finishes.'}
          </EmptyState>
        ) : (
          <InterviewWorkspace key={`${id}:${current.turn_number}`} question={turnToQuestion(s!, current)} totalQuestions={s!.turns?.length ?? 1}
            onSubmit={(questionId, answer) => submitInterviewAnswer(id, questionId, answer)} />
        )}
      </div>
    </div>
  );
}
