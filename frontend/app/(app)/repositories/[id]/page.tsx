'use client';
import Link from 'next/link';
import { use, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button, EmptyState, ErrorState, EvidencePanel, PageHeader, SectionHeader, SkeletonRows, StatusIndicator } from '@/components/shared';
import { AnalysisProgress } from '@/components/repositories/AnalysisProgress';
import { endpoints, qk } from '@/lib/api/endpoints';
import { errorMessage } from '@/lib/api/errors';
import { isVerified, type Competency } from '@/lib/api/types';
import { githubCommitUrl, githubRepoUrl } from '@/lib/github/links';
import { formatDateTime, humanize, shortSha } from '@/lib/utils';

export default function RepositoryPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const qc = useQueryClient();
  const repo = useQuery({ queryKey: qk.repository(id), queryFn: () => endpoints.repository(id) });
  const skills = useQuery({ queryKey: qk.skills, queryFn: endpoints.skills });
  const [jobId, setJobId] = useState<string | null>(null);
  const rerun = useMutation({ mutationFn: () => endpoints.startAnalysis(id, crypto.randomUUID()), onSuccess: (j) => setJobId(j.job_id) });

  const competencies = useMemo(() => (skills.data?.items ?? []).filter((c) => c.repository_id === id), [skills.data, id]);
  const byCategory = useMemo(() => {
    const m = new Map<string, Competency[]>();
    for (const c of competencies) m.set(c.category || 'Uncategorised', [...(m.get(c.category || 'Uncategorised') ?? []), c]);
    return [...m.entries()].sort(([a], [b]) => a.localeCompare(b));
  }, [competencies]);

  if (repo.isLoading) return <div className="page pt-14"><SkeletonRows rows={5} label="Loading repository" /></div>;
  if (repo.isError) return <div className="page pt-14"><ErrorState error={repo.error} onRetry={() => repo.refetch()} action={<Button variant="link" asChild><Link href="/repositories">Back to repositories</Link></Button>} /></div>;
  const r = repo.data!;
  const repoUrl = githubRepoUrl(r.github_owner, r.github_repo);
  const commitUrl = githubCommitUrl(r.github_owner, r.github_repo, r.latest_commit_sha);
  const unknown = competencies.flatMap((c) => c.evidence ?? []).filter((e) => !e.attribution_status || e.attribution_status === 'unknown').length;
  const thin = competencies.filter((c) => (c.evidence ?? []).length === 0 || c.verification_status === 'insufficient_evidence');

  return (
    <div className="page">
      <PageHeader
        eyebrow={<Link href="/repositories" className="hover:text-accent">Repositories</Link>}
        title={<span className="font-mono text-2xl md:text-3xl">{r.github_owner}/{r.github_repo}</span>}
        actions={<Button variant="secondary" onClick={() => rerun.mutate()} pending={rerun.isPending} pendingLabel="Starting…" disabled={r.status === 'analyzing'}>Re-run analysis</Button>}
      />

      <dl className="grid-12 mt-8 gap-y-5 text-sm">
        <div className="col-span-2 md:col-span-2 lg:col-span-3"><dt className="eyebrow">Status</dt><dd className="mt-1"><StatusIndicator status={r.status} /></dd></div>
        <div className="col-span-2 md:col-span-2 lg:col-span-3"><dt className="eyebrow">Pinned commit</dt><dd className="mt-1 font-mono">{commitUrl ? <a className="link" href={commitUrl} target="_blank" rel="noopener noreferrer">{shortSha(r.latest_commit_sha)}</a> : 'Not yet pinned'}</dd></div>
        <div className="col-span-2 md:col-span-2 lg:col-span-3"><dt className="eyebrow">Branch</dt><dd className="mt-1 font-mono">{r.default_branch || '—'}</dd></div>
        <div className="col-span-2 md:col-span-2 lg:col-span-3"><dt className="eyebrow">Updated</dt><dd className="mt-1">{formatDateTime(r.updated_at)}</dd></div>
        {repoUrl && <div className="col-span-4 md:col-span-8 lg:col-span-12"><dd><a className="link font-mono text-[0.8125rem]" href={repoUrl} target="_blank" rel="noopener noreferrer">{repoUrl}</a></dd></div>}
      </dl>
      {rerun.isError && <p role="alert" className="mt-4 text-sm text-error">{errorMessage(rerun.error)}</p>}
      {(jobId || r.status === 'analyzing' || r.status === 'pending' || r.status === 'failed') && (r.latest_job_id || jobId) && (
        <div className="mt-6 max-w-xl"><AnalysisProgress jobId={(jobId ?? r.latest_job_id)!} onDone={() => { qc.invalidateQueries({ queryKey: qk.repository(id) }); qc.invalidateQueries({ queryKey: qk.skills }); }} /></div>
      )}

      <section aria-labelledby="comp-h" className="mt-14">
        <SectionHeader id="comp-h" title="Competencies and evidence" description="Extracted from the pinned commit. Repository evidence alone is provisional until checked by interview or assessment." />
        {skills.isLoading ? <SkeletonRows label="Loading competencies" /> : skills.isError ? <ErrorState className="mt-4" error={skills.error} onRetry={() => skills.refetch()} /> : competencies.length === 0 ? (
          <EmptyState title={r.status === 'analyzed' ? 'No competencies were extracted' : 'No competencies yet'}>
            {r.status === 'analyzed' ? 'The analysis finished without finding enough evidence to support a competency claim.' : 'Competencies appear here when the analysis succeeds.'}
          </EmptyState>
        ) : (
          <div className="mt-2 space-y-10">
            {byCategory.map(([cat, items]) => (
              <div key={cat}>
                <h3 className="eyebrow mt-6">{humanize(cat)}</h3>
                <ul className="mt-2">
                  {items.map((c) => (
                    <li key={c.skill_id} className="border-t border-rule py-4">
                      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
                        <p className="text-base font-medium">{c.skill_name}</p>
                        <div className="flex items-center gap-5 text-sm">
                          <StatusIndicator status={c.verification_status ?? 'provisional'} />
                          <span className="num text-muted" title="Coverage-based confidence, not a calibrated probability">Confidence {Math.round((c.confidence ?? 0) * (c.confidence && c.confidence <= 1 ? 100 : 1))}%</span>
                          {!isVerified(c) && <Link className="link" href={`/verification?skill=${encodeURIComponent(c.skill_id)}&repository=${encodeURIComponent(id)}`}>Verify</Link>}
                        </div>
                      </div>
                      {(c.assessment_topics ?? []).length > 0 && <p className="mt-1 text-sm text-muted">Assessment topics: {(c.assessment_topics ?? []).join(' · ')}</p>}
                      <EvidencePanel className="mt-3" title="Code evidence" evidence={c.evidence ?? []} owner={r.github_owner} repo={r.github_repo} sha={c.commit_sha ?? r.latest_commit_sha} />
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </section>

      {competencies.length > 0 && (
        <section aria-labelledby="gaps-h" className="mt-14">
          <SectionHeader id="gaps-h" title="Missing or uncertain evidence" />
          <ul className="mt-3 space-y-2 text-sm">
            <li>{unknown === 0 ? 'Every evidence reference has an attribution status.' : `${unknown} evidence reference${unknown === 1 ? '' : 's'} could not be attributed to an individual author.`}</li>
            {thin.length > 0 ? thin.map((c) => <li key={c.skill_id}>{c.skill_name}: insufficient file-level evidence.</li>) : <li>No competency is missing file-level evidence.</li>}
          </ul>
        </section>
      )}
    </div>
  );
}
