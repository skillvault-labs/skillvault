'use client';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { Suspense, useMemo, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { useMutation, useQuery } from '@tanstack/react-query';
import { Button, EmptyState, ErrorState, FormField, PageHeader, SectionHeader, Select, SkeletonRows, StatusIndicator, Table, TBody, TD, TH, THead, TR } from '@/components/shared';
import { endpoints, qk } from '@/lib/api/endpoints';
import { errorMessage } from '@/lib/api/errors';
import { formatDateTime } from '@/lib/utils';

export default function VerificationPage() {
  return <Suspense><Verification /></Suspense>;
}

function Verification() {
  const router = useRouter();
  const params = useSearchParams();
  const skills = useQuery({ queryKey: qk.skills, queryFn: endpoints.skills });
  const interviews = useQuery({ queryKey: qk.interviews, queryFn: endpoints.interviews });
  const assessments = useQuery({ queryKey: qk.assessments, queryFn: endpoints.assessments });
  const [skillId, setSkillId] = useState(params.get('skill') ?? '');
  const skill = useMemo(() => skills.data?.items.find((s) => s.skill_id === skillId), [skills.data, skillId]);

  const startInterview = useMutation({
    mutationFn: () => endpoints.startInterview({ repository_id: skill!.repository_id!, target_skills: [skill!.skill_id] }),
    onSuccess: (s) => router.push(`/interview/${encodeURIComponent(s.interview_id)}`),
  });
  const startAssessment = useMutation({
    mutationFn: () => endpoints.createAssessment({ skill_id: skill!.skill_id, skill_name: skill!.skill_name, repository_id: skill!.repository_id ?? null, difficulty: 'intermediate' }),
    onSuccess: (a) => router.push(`/assessment/${encodeURIComponent(a.assessment_id)}`),
  });
  const err = startInterview.error ?? startAssessment.error;

  return (
    <div className="page">
      <PageHeader eyebrow="Checks" title="Verification" description="Repository evidence is provisional. A project-defence interview and a practical assessment test whether you understand the code." />

      <section aria-labelledby="start-h" className="mt-10 max-w-2xl">
        <SectionHeader id="start-h" title="Start a check" />
        {skills.isLoading ? <SkeletonRows rows={2} label="Loading competencies" /> : skills.isError ? <ErrorState className="mt-4" error={skills.error} onRetry={() => skills.refetch()} /> : skills.data!.items.length === 0 ? (
          <EmptyState title="Nothing to verify yet" action={<Button asChild variant="secondary"><Link href="/repositories">Import a repository</Link></Button>}>Checks are generated from competencies found in an analysed repository.</EmptyState>
        ) : (
          <div className="mt-5 space-y-4">
            <FormField label="Competency">
              <Select value={skillId} onChange={(e) => setSkillId(e.target.value)}>
                <option value="">Choose a competency…</option>
                {skills.data!.items.map((s) => <option key={s.skill_id} value={s.skill_id}>{s.skill_name} ({s.category})</option>)}
              </Select>
            </FormField>
            <div className="flex flex-wrap gap-3">
              <Button disabled={!skill?.repository_id || startAssessment.isPending} pending={startInterview.isPending} pendingLabel="Starting…" onClick={() => startInterview.mutate()}>Start interview</Button>
              <Button variant="secondary" disabled={!skill || startInterview.isPending} pending={startAssessment.isPending} pendingLabel="Generating…" onClick={() => startAssessment.mutate()}>Start practical assessment</Button>
            </div>
            {err && <p role="alert" className="text-sm text-error">{errorMessage(err)}</p>}
          </div>
        )}
      </section>

      <section aria-labelledby="hist-h" className="mt-14">
        <SectionHeader id="hist-h" title="Your checks" />
        {interviews.isLoading || assessments.isLoading ? <SkeletonRows label="Loading checks" /> : interviews.isError || assessments.isError ? (
          <ErrorState className="mt-4" error={interviews.error ?? assessments.error} onRetry={() => { interviews.refetch(); assessments.refetch(); }} />
        ) : (interviews.data!.items.length + assessments.data!.items.length) === 0 ? (
          <EmptyState title="No checks started" />
        ) : (
          <Table caption="Interviews and assessments">
            <THead><tr><TH>Type</TH><TH>Subject</TH><TH>Status</TH><TH className="text-right">Score</TH><TH>Started</TH></tr></THead>
            <TBody>
              {interviews.data!.items.map((i) => (
                <TR key={i.interview_id}>
                  <TD><Link className="hover:text-accent hover:underline" href={`/interview/${encodeURIComponent(i.interview_id)}`}>Interview</Link></TD>
                  <TD>{(i.target_skills ?? []).join(', ') || '—'}</TD>
                  <TD><StatusIndicator status={i.status} /></TD>
                  <TD className="num text-right">{i.status === 'completed' ? Math.round(i.overall_score ?? 0) : '—'}</TD>
                  <TD className="text-muted">{formatDateTime(i.created_at)}</TD>
                </TR>
              ))}
              {assessments.data!.items.map((a) => (
                <TR key={a.assessment_id}>
                  <TD><Link className="hover:text-accent hover:underline" href={`/assessment/${encodeURIComponent(a.assessment_id)}`}>Assessment</Link></TD>
                  <TD>{a.skill_name}</TD>
                  <TD><StatusIndicator status={a.status} /></TD>
                  <TD className="num text-right">{a.result ? Math.round(a.result.score) : '—'}</TD>
                  <TD className="text-muted">{formatDateTime(a.created_at)}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        )}
      </section>
    </div>
  );
}
