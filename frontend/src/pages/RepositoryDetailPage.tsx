import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, ExternalLink, RefreshCw } from 'lucide-react';
import { AppShell } from '../components/AppShell';
import { LoadingLine, NoticeBanner, PageHeader, StatusBadge } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { buildPinnedGitHubUrl, formatRelativeDate, makeIdempotencyKey } from '../lib/validation';

const TERMINAL_JOB_STATUSES = new Set(['succeeded', 'failed', 'cancelled']);

export function RepositoryDetailPage() {
  const { repositoryId = '' } = useParams();
  const { api } = useAuth();
  const queryClient = useQueryClient();

  const repoQuery = useQuery({
    queryKey: ['repository', repositoryId],
    queryFn: ({ signal }) => api.getRepository(repositoryId, signal),
    enabled: Boolean(repositoryId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === 'pending' || status === 'analyzing' ? 3000 : false;
    },
  });

  const latestJobId = repoQuery.data?.latest_job_id ?? null;

  const jobQuery = useQuery({
    queryKey: ['job', latestJobId],
    queryFn: ({ signal }) => api.getJob(latestJobId!, signal),
    enabled: Boolean(latestJobId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status && !TERMINAL_JOB_STATUSES.has(status) ? 2500 : false;
    },
  });

  const skillsQuery = useQuery({
    queryKey: ['skills', repositoryId],
    queryFn: ({ signal }) => api.listSkills(repositoryId, 100, undefined, signal),
    enabled: Boolean(repositoryId),
  });

  const reanalyzeMutation = useMutation({
    mutationFn: () => api.startAnalysis({ repository_id: repositoryId }, makeIdempotencyKey('reanalyze')),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['repository', repositoryId] });
      await queryClient.invalidateQueries({ queryKey: ['job'] });
    },
  });

  const retryJobMutation = useMutation({
    mutationFn: (jobId: string) => api.retryJob(jobId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['repository', repositoryId] });
      await queryClient.invalidateQueries({ queryKey: ['job', latestJobId] });
    },
  });

  if (repoQuery.isLoading) {
    return (
      <AppShell>
        <LoadingLine label="Loading repository details…" />
      </AppShell>
    );
  }

  if (repoQuery.error || !repoQuery.data) {
    return (
      <AppShell>
        <Link to="/repositories" className="mb-6 inline-flex items-center gap-1.5 text-sm text-[#525252] hover:text-[#171717]">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Back to repositories</span>
        </Link>
        <NoticeBanner tone="error" title="Could not load repository">
          {repoQuery.error instanceof Error ? repoQuery.error.message : 'Repository not found.'}
        </NoticeBanner>
      </AppShell>
    );
  }

  const repo = repoQuery.data;
  const job = jobQuery.data;
  const competencies = skillsQuery.data?.items ?? [];
  const snapshot = job?.result?.snapshot;

  const detectedCategories = Array.from(new Set(competencies.map((c) => c.category))).sort();

  return (
    <AppShell>
      <Link to="/repositories" className="mb-5 inline-flex items-center gap-1.5 text-sm text-[#525252] hover:text-[#171717]">
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        <span>Back to repositories</span>
      </Link>

      <PageHeader
        eyebrow="Repository Intelligence"
        title={`${repo.github_owner}/${repo.github_repo}`}
        description="Pinned commit provenance and validated repository-level evidence extracted by AWS Bedrock and Strands Agents."
        action={
          <div className="flex flex-wrap items-center gap-3">
            <a
              href={repo.repository_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-sm border border-[#E4E2DC] bg-white px-3.5 py-2 text-sm font-medium text-[#171717] hover:border-[#171717]"
            >
              <span>GitHub</span>
              <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
            <button
              type="button"
              onClick={() => reanalyzeMutation.mutate()}
              disabled={reanalyzeMutation.isPending || repo.status === 'analyzing'}
              className="inline-flex items-center gap-1.5 rounded-sm bg-[#2447D5] px-4 py-2 text-sm font-medium text-white hover:bg-[#1C39B0] disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${reanalyzeMutation.isPending ? 'animate-spin' : ''}`} aria-hidden="true" />
              <span>Run analysis</span>
            </button>
          </div>
        }
      />

      {/* Explicit epistemic notice */}
      <div className="mb-6">
        <NoticeBanner tone="info" title="Repository evidence is provisional">
          Signals extracted from public repository files do not verify individual authorship. Complete a project defence interview and practical assessment to verify a skill individually.
        </NoticeBanner>
      </div>

      {/* Provenance Strip */}
      <section aria-label="Snapshot provenance" className="grid gap-px border border-[#E4E2DC] bg-[#E4E2DC] sm:grid-cols-2 lg:grid-cols-4">
        <div className="bg-white p-5">
          <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Repository status</p>
          <div className="mt-2">
            <StatusBadge status={repo.status} />
          </div>
        </div>
        <div className="bg-white p-5">
          <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Pinned commit SHA</p>
          <p className="mt-2 break-all font-mono text-xs text-[#171717]">
            {repo.latest_commit_sha ?? 'Awaiting snapshot'}
          </p>
          <p className="mt-1 text-xs text-[#737373]">Branch: {repo.default_branch}</p>
        </div>
        <div className="bg-white p-5">
          <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Snapshot coverage</p>
          <p className="mt-2 font-mono text-sm tabular-nums text-[#171717]">
            {snapshot?.files_analyzed !== undefined
              ? `${snapshot.files_analyzed} / ${snapshot.eligible_files ?? snapshot.files_analyzed} files`
              : '—'}
          </p>
          <p className="mt-1 text-xs text-[#737373]">Bounded source sampling</p>
        </div>
        <div className="bg-white p-5">
          <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Provisional score</p>
          <p className="mt-2 font-mono text-2xl font-semibold tabular-nums text-[#171717]">
            {repo.status === 'analyzed' ? `${repo.overall_score.toFixed(1)}` : '—'}
          </p>
          <p className="mt-1 text-xs text-[#737373]">{competencies.length} competencies recorded</p>
        </div>
      </section>

      {/* Async Job Status Card */}
      {job && (
        <section aria-labelledby="job-status-title" className="mt-8 rounded-sm border border-[#E4E2DC] bg-white p-6">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 id="job-status-title" className="text-sm font-semibold">Latest analysis job</h2>
              <p className="mt-0.5 font-mono text-xs text-[#737373]">
                {job.job_id} · Attempt {job.attempt}/{job.max_attempts} · Updated {formatRelativeDate(job.updated_at)}
              </p>
            </div>
            <div className="flex items-center gap-3">
              <StatusBadge status={job.status} />
              {job.status === 'failed' && (
                <button
                  type="button"
                  onClick={() => retryJobMutation.mutate(job.job_id)}
                  disabled={retryJobMutation.isPending}
                  className="rounded-sm border border-[#171717] bg-white px-3 py-1.5 text-xs font-medium text-[#171717] hover:bg-[#F7F6F2] disabled:opacity-50"
                >
                  {retryJobMutation.isPending ? 'Retrying…' : 'Retry job'}
                </button>
              )}
            </div>
          </div>

          {job.status === 'failed' && job.error && (
            <div className="mt-4">
              <NoticeBanner tone="error" title={job.error_code ?? 'Analysis failed'}>
                {job.error}
              </NoticeBanner>
            </div>
          )}

          {(job.status === 'queued' || job.status === 'running' || job.status === 'retrying') && (
            <p className="mt-4 text-sm text-[#525252]">
              Polling backend status automatically. Analysis executes on the asynchronous SQS worker using GitHub snapshot ingestion and AWS Bedrock Strands agents.
            </p>
          )}
        </section>
      )}

      {/* Detected Categories */}
      {detectedCategories.length > 0 && (
        <section className="mt-8">
          <h2 className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Detected domains</h2>
          <div className="mt-3 flex flex-wrap gap-2">
            {detectedCategories.map((category) => (
              <span
                key={category}
                className="rounded-sm border border-[#E4E2DC] bg-white px-2.5 py-1 text-xs font-medium text-[#171717]"
              >
                {category}
              </span>
            ))}
          </div>
        </section>
      )}

      {/* Competencies & Evidence */}
      <section aria-labelledby="evidence-list-title" className="mt-8">
        <div className="mb-4 flex items-center justify-between">
          <h2 id="evidence-list-title" className="text-lg font-semibold">Extracted competencies &amp; evidence</h2>
          <Link
            to={`/interviews?repositoryId=${encodeURIComponent(repo.repository_id)}`}
            className="text-sm font-medium text-[#2447D5] hover:underline"
          >
            Start project defence →
          </Link>
        </div>

        {skillsQuery.isLoading ? (
          <LoadingLine label="Loading evidence…" />
        ) : competencies.length === 0 ? (
          <div className="rounded-sm border border-[#E4E2DC] bg-white p-8 text-sm text-[#525252]">
            {repo.status === 'pending' || repo.status === 'analyzing'
              ? 'No competencies persisted yet. Evidence will appear here once the analysis job completes.'
              : 'No competencies were extracted for this repository snapshot.'}
          </div>
        ) : (
          <div className="space-y-4">
            {competencies.map((comp) => (
              <article key={comp.skill_id} className="rounded-sm border border-[#E4E2DC] bg-white p-6">
                <div className="flex flex-col gap-3 border-b border-[#E4E2DC] pb-4 sm:flex-row sm:items-start sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2.5">
                      <h3 className="text-base font-semibold text-[#171717]">{comp.skill_name}</h3>
                      <StatusBadge status={comp.verification_status} />
                    </div>
                    <p className="mt-1 text-xs text-[#737373]">
                      Category: {comp.category} · Confidence: {Math.round(comp.confidence * 100)}%
                    </p>
                  </div>
                  <div className="text-left sm:text-right">
                    <p className="font-mono text-lg font-semibold tabular-nums text-[#171717]">
                      {comp.score.toFixed(1)}
                    </p>
                    <p className="text-[11px] uppercase tracking-[0.08em] text-[#737373]">Score</p>
                  </div>
                </div>

                {comp.evidence.length === 0 ? (
                  <p className="mt-4 text-sm text-[#737373]">
                    Insufficient validated source evidence for this competency.
                  </p>
                ) : (
                  <ul className="mt-4 divide-y divide-[#E4E2DC]">
                    {comp.evidence.map((ev, idx) => {
                      const pinnedUrl = buildPinnedGitHubUrl(
                        repo.repository_url,
                        ev.commit_sha ?? repo.latest_commit_sha,
                        ev.file_path,
                        ev.start_line,
                        ev.end_line,
                      );
                      return (
                        <li key={`${ev.file_path}:${ev.start_line}:${idx}`} className="py-3 first:pt-0 last:pb-0">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <code className="break-all text-xs font-medium text-[#171717]">
                              {ev.file_path}:{ev.start_line}–{ev.end_line}
                            </code>
                            <div className="flex items-center gap-3">
                              <span className="text-[11px] uppercase tracking-[0.08em] text-[#737373]">
                                Attribution: {ev.attribution_status}
                              </span>
                              {pinnedUrl && (
                                <a
                                  href={pinnedUrl}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-1 text-xs font-medium text-[#2447D5] hover:underline"
                                >
                                  <span>View at commit</span>
                                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                                </a>
                              )}
                            </div>
                          </div>
                          <p className="mt-1.5 text-sm text-[#525252]">{ev.description}</p>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </article>
            ))}
          </div>
        )}
      </section>
    </AppShell>
  );
}
