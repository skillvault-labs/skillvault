import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowRight, FolderGit2, Plus } from 'lucide-react';
import { AppShell } from '../components/AppShell';
import { EmptyState, LoadingLine, NoticeBanner, PageHeader, StatusBadge } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { formatRelativeDate, isVerifiedStatus } from '../lib/validation';

export function DashboardPage() {
  const { api } = useAuth();

  const reposQuery = useQuery({
    queryKey: ['repositories'],
    queryFn: ({ signal }) => api.listRepositories(25, undefined, signal),
  });

  const skillsQuery = useQuery({
    queryKey: ['competencies'],
    queryFn: ({ signal }) => api.listCompetencies(undefined, 100, undefined, signal),
  });

  const jobsQuery = useQuery({
    queryKey: ['jobs'],
    queryFn: ({ signal }) => api.listJobs(10, undefined, signal),
  });

  const isLoading = reposQuery.isLoading || skillsQuery.isLoading || jobsQuery.isLoading;
  const error = reposQuery.error ?? skillsQuery.error ?? jobsQuery.error;

  const repos = reposQuery.data?.items ?? [];
  const competencies = skillsQuery.data?.items ?? [];
  const jobs = jobsQuery.data?.items ?? [];

  const analyzedCount = repos.filter((r) => r.status === 'analyzed').length;
  const activeCount = repos.filter((r) => r.status === 'pending' || r.status === 'analyzing').length;
  const verifiedCount = competencies.filter((c) => isVerifiedStatus(c.verification_status)).length;
  const provisionalCount = competencies.length - verifiedCount;

  return (
    <AppShell>
      <PageHeader
        eyebrow="Overview"
        title="Dashboard"
        description="Live summary of your imported repositories, asynchronous analysis jobs, and competency verification status."
        action={
          <Link
            to="/repositories"
            className="inline-flex items-center gap-2 rounded-sm bg-[#2447D5] px-4 py-2 text-sm font-medium text-white hover:bg-[#1C39B0]"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            <span>Import repository</span>
          </Link>
        }
      />

      {error && (
        <div className="mb-6">
          <NoticeBanner tone="error" title="Could not load dashboard data">
            {error instanceof Error ? error.message : 'The SkillVault backend is currently unavailable.'}
          </NoticeBanner>
        </div>
      )}

      {isLoading ? (
        <LoadingLine label="Fetching repositories, jobs, and competencies…" />
      ) : (
        <>
          {/* Summary metrics from real backend records only */}
          <section aria-label="Summary metrics" className="grid gap-px border border-[#E4E2DC] bg-[#E4E2DC] sm:grid-cols-2 lg:grid-cols-4">
            <div className="bg-white p-6">
              <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Repositories</p>
              <p className="mt-2 font-mono text-3xl font-semibold tabular-nums text-[#171717]">{repos.length}</p>
              <p className="mt-1 text-xs text-[#525252]">
                {analyzedCount} analyzed · {activeCount} in queue
              </p>
            </div>
            <div className="bg-white p-6">
              <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Competencies</p>
              <p className="mt-2 font-mono text-3xl font-semibold tabular-nums text-[#171717]">{competencies.length}</p>
              <p className="mt-1 text-xs text-[#525252]">
                {verifiedCount} verified · {provisionalCount} provisional
              </p>
            </div>
            <div className="bg-white p-6">
              <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Analysis jobs</p>
              <p className="mt-2 font-mono text-3xl font-semibold tabular-nums text-[#171717]">{jobs.length}</p>
              <p className="mt-1 text-xs text-[#525252]">
                {jobs.filter((j) => j.status === 'succeeded').length} succeeded · {jobs.filter((j) => j.status === 'failed').length} failed
              </p>
            </div>
            <div className="bg-white p-6">
              <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Verification progress</p>
              <p className="mt-2 font-mono text-3xl font-semibold tabular-nums text-[#171717]">
                {competencies.length > 0 ? `${verifiedCount}/${competencies.length}` : '0/0'}
              </p>
              <p className="mt-1 text-xs text-[#525252]">
                Verified skills require defence &amp; assessment
              </p>
            </div>
          </section>

          {repos.length === 0 ? (
            <div className="mt-8">
              <EmptyState
                icon={<FolderGit2 className="h-5 w-5" aria-hidden="true" />}
                title="No repositories imported yet"
                description="Import a public GitHub repository to run pinned source analysis with AWS Bedrock and Strands Agents."
                action={
                  <Link
                    to="/repositories"
                    className="inline-flex items-center gap-2 rounded-sm bg-[#2447D5] px-4 py-2 text-sm font-medium text-white hover:bg-[#1C39B0]"
                  >
                    <span>Import your first repository</span>
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                }
              />
            </div>
          ) : (
            <div className="mt-10 grid gap-8 lg:grid-cols-2">
              {/* Recent Repositories */}
              <section aria-labelledby="recent-repos-title" className="rounded-sm border border-[#E4E2DC] bg-white">
                <div className="flex items-center justify-between border-b border-[#E4E2DC] px-6 py-4">
                  <h2 id="recent-repos-title" className="text-sm font-semibold">Repositories</h2>
                  <Link to="/repositories" className="text-xs font-medium text-[#2447D5] hover:underline">
                    View all
                  </Link>
                </div>
                <ul className="divide-y divide-[#E4E2DC]">
                  {repos.slice(0, 5).map((repo) => (
                    <li key={repo.repository_id} className="flex items-center justify-between gap-4 px-6 py-4">
                      <div className="min-w-0">
                        <Link
                          to={`/repositories/${repo.repository_id}`}
                          className="truncate text-sm font-medium text-[#171717] hover:text-[#2447D5]"
                        >
                          {repo.github_owner}/{repo.github_repo}
                        </Link>
                        <p className="mt-0.5 text-xs text-[#737373]">
                          {repo.competency_count} competencies · {repo.latest_commit_sha ? repo.latest_commit_sha.slice(0, 7) : 'unpinned'}
                        </p>
                      </div>
                      <StatusBadge status={repo.status} />
                    </li>
                  ))}
                </ul>
              </section>

              {/* Recent Activity (Jobs) */}
              <section aria-labelledby="recent-jobs-title" className="rounded-sm border border-[#E4E2DC] bg-white">
                <div className="flex items-center justify-between border-b border-[#E4E2DC] px-6 py-4">
                  <h2 id="recent-jobs-title" className="text-sm font-semibold">Recent activity</h2>
                  <span className="text-xs text-[#737373]">Latest jobs</span>
                </div>
                {jobs.length === 0 ? (
                  <p className="px-6 py-8 text-sm text-[#737373]">No asynchronous jobs recorded yet.</p>
                ) : (
                  <ul className="divide-y divide-[#E4E2DC]">
                    {jobs.slice(0, 6).map((job) => (
                      <li key={job.job_id} className="flex items-center justify-between gap-4 px-6 py-4">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-[#171717]">
                            {job.job_type.replace(/_/g, ' ')}
                          </p>
                          <p className="mt-0.5 text-xs text-[#737373]">
                            {formatRelativeDate(job.updated_at)}
                          </p>
                        </div>
                        <StatusBadge status={job.status} />
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </div>
          )}

          {/* Competency Overview */}
          {competencies.length > 0 && (
            <section aria-labelledby="competency-overview-title" className="mt-10 rounded-sm border border-[#E4E2DC] bg-white">
              <div className="flex items-center justify-between border-b border-[#E4E2DC] px-6 py-4">
                <h2 id="competency-overview-title" className="text-sm font-semibold">Competency overview</h2>
                <Link to="/portfolio" className="text-xs font-medium text-[#2447D5] hover:underline">
                  Open portfolio
                </Link>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[#E4E2DC] bg-[#F7F6F2] text-[11px] uppercase tracking-[0.08em] text-[#737373]">
                    <tr>
                      <th className="px-6 py-3 font-medium">Skill</th>
                      <th className="px-6 py-3 font-medium">Category</th>
                      <th className="px-6 py-3 font-medium">Status</th>
                      <th className="px-6 py-3 text-right font-medium">Evidence</th>
                      <th className="px-6 py-3 text-right font-medium">Confidence</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E4E2DC]">
                    {competencies.slice(0, 8).map((comp) => (
                      <tr key={`${comp.repository_id ?? 'all'}-${comp.skill_id}`}>
                        <td className="px-6 py-3.5 font-medium text-[#171717]">{comp.skill_name}</td>
                        <td className="px-6 py-3.5 text-[#525252]">{comp.category}</td>
                        <td className="px-6 py-3.5">
                          <StatusBadge status={comp.verification_status} />
                        </td>
                        <td className="px-6 py-3.5 text-right font-mono tabular-nums text-[#525252]">
                          {comp.evidence.length}
                        </td>
                        <td className="px-6 py-3.5 text-right font-mono tabular-nums text-[#171717]">
                          {Math.round(comp.confidence * 100)}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </>
      )}
    </AppShell>
  );
}
