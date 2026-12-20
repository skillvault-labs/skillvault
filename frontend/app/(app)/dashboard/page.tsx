'use client';
import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import { Button, EditorialNumber, EmptyState, ErrorState, PageHeader, SectionHeader, SkeletonRows, StatusIndicator, Table, TBody, TD, TH, THead, TR } from '@/components/shared';
import { endpoints, qk } from '@/lib/api/endpoints';
import { isVerified, type Job, type Portfolio, type Repository } from '@/lib/api/types';
import { formatDateTime } from '@/lib/utils';

function nextAction(p: Portfolio, repos: Repository[], jobs: Job[]) {
  if (repos.length === 0) return { text: 'Import your first repository so SkillVault can extract evidence.', href: '/repositories', label: 'Import a repository' };
  const running = jobs.find((j) => j.status === 'queued' || j.status === 'running' || j.status === 'retrying');
  if (running && running.repository_id) return { text: 'An analysis is in progress. Check its status.', href: `/repositories/${encodeURIComponent(running.repository_id)}`, label: 'View analysis' };
  const failed = repos.find((r) => r.status === 'failed');
  if (failed) return { text: `Analysis of ${failed.github_owner}/${failed.github_repo} failed. Retry it.`, href: `/repositories/${encodeURIComponent(failed.repository_id)}`, label: 'Open repository' };
  const provisional = (p.competencies ?? []).find((c) => !isVerified(c));
  if (provisional) return { text: `“${provisional.skill_name}” is provisional. Defend it in an interview or assessment.`, href: `/verification?skill=${encodeURIComponent(provisional.skill_id)}`, label: 'Start verification' };
  return { text: 'Every competency on your record is verified.', href: '/repositories', label: 'Add another repository' };
}

export default function DashboardPage() {
  const portfolio = useQuery({ queryKey: qk.portfolio, queryFn: endpoints.portfolio });
  const repos = useQuery({ queryKey: qk.repositories, queryFn: () => endpoints.repositories() });
  const jobs = useQuery({ queryKey: qk.jobs, queryFn: endpoints.jobs });

  const loading = portfolio.isLoading || repos.isLoading || jobs.isLoading;
  const error = portfolio.error ?? repos.error ?? jobs.error;
  const p = portfolio.data;
  const total = p?.total_competency_count ?? p?.competencies?.length ?? 0;
  const verified = p?.verified_competency_count ?? (p?.competencies ?? []).filter(isVerified).length;
  const latest = [...(jobs.data?.items ?? [])].filter((j) => j.job_type === undefined || j.job_type === 'repository_analysis').sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)))[0];
  const action = p && repos.data && jobs.data ? nextAction(p, repos.data.items, jobs.data.items) : null;

  return (
    <div className="page">
      <PageHeader eyebrow="Competency record" title={p?.display_name ? p.display_name : 'Your record'} description={p?.headline || 'What your code shows, and what you have defended.'} />
      {loading ? <div className="mt-10"><SkeletonRows rows={6} label="Loading your record" /></div> : error ? (
        <ErrorState className="mt-10" error={error} onRetry={() => { portfolio.refetch(); repos.refetch(); jobs.refetch(); }} />
      ) : (
        <>
          {action && (
            <section aria-labelledby="next-h" className="mt-10 border-l-2 border-accent bg-surface p-5">
              <h2 id="next-h" className="eyebrow">Next action</h2>
              <p className="mt-2 text-base">{action.text}</p>
              <Button asChild className="mt-4"><Link href={action.href}>{action.label}</Link></Button>
            </section>
          )}

          <section aria-label="Summary" className="grid-12 mt-12 gap-y-8">
            <div className="col-span-2 md:col-span-2 lg:col-span-3"><EditorialNumber label="Verified" value={verified} detail="Defended by interview or assessment" /></div>
            <div className="col-span-2 md:col-span-2 lg:col-span-3"><EditorialNumber label="Provisional" value={Math.max(total - verified, 0)} detail="Repository evidence only" /></div>
            <div className="col-span-2 md:col-span-2 lg:col-span-3"><EditorialNumber label="Repositories" value={repos.data!.items.length} /></div>
            <div className="col-span-2 md:col-span-2 lg:col-span-3">
              <div className="border-t border-ink pt-3">
                <p className="eyebrow">Latest analysis</p>
                <div className="mt-3">{latest ? <StatusIndicator status={latest.status} /> : <span className="text-muted">None yet</span>}</div>
                {latest && <p className="mt-2 text-sm text-muted">{formatDateTime(latest.updated_at ?? latest.created_at)}</p>}
              </div>
            </div>
          </section>

          <section aria-labelledby="repos-h" className="mt-14">
            <SectionHeader id="repos-h" title="Repositories" actions={<Link className="link text-sm" href="/repositories">Manage</Link>} />
            {repos.data!.items.length === 0 ? <EmptyState title="No repositories imported" /> : (
              <Table caption="Repositories on your record">
                <THead><tr><TH>Repository</TH><TH>Status</TH><TH className="text-right">Competencies</TH><TH>Updated</TH></tr></THead>
                <TBody>
                  {repos.data!.items.map((r) => (
                    <TR key={r.repository_id}>
                      <TD><Link className="font-medium hover:text-accent hover:underline" href={`/repositories/${encodeURIComponent(r.repository_id)}`}>{r.github_owner}/{r.github_repo}</Link></TD>
                      <TD><StatusIndicator status={r.status} /></TD>
                      <TD className="num text-right">{r.competency_count ?? 0}</TD>
                      <TD className="text-muted">{formatDateTime(r.updated_at)}</TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            )}
          </section>

          <section aria-labelledby="comp-h" className="mt-14">
            <SectionHeader id="comp-h" title="Competencies" />
            {(p!.competencies ?? []).length === 0 ? <EmptyState title="No competencies yet">They appear after a repository analysis succeeds.</EmptyState> : (
              <Table caption="Competencies">
                <THead><tr><TH>Competency</TH><TH>Category</TH><TH>Status</TH><TH className="text-right">Evidence</TH></tr></THead>
                <TBody>
                  {(p!.competencies ?? []).map((c) => (
                    <TR key={c.skill_id}>
                      <TD className="font-medium">{c.repository_id ? <Link className="hover:text-accent hover:underline" href={`/repositories/${encodeURIComponent(c.repository_id)}`}>{c.skill_name}</Link> : c.skill_name}</TD>
                      <TD className="text-muted">{c.category}</TD>
                      <TD><StatusIndicator status={c.verification_status ?? 'provisional'} /></TD>
                      <TD className="num text-right">{(c.evidence ?? []).length}</TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            )}
          </section>
        </>
      )}
    </div>
  );
}
