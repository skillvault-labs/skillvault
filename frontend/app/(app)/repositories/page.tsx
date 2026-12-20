'use client';
import Link from 'next/link';
import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button, EmptyState, ErrorState, FormField, Input, PageHeader, SectionHeader, SkeletonRows, StatusIndicator, Table, TBody, TD, TH, THead, TR } from '@/components/shared';
import { endpoints, qk } from '@/lib/api/endpoints';
import { errorMessage } from '@/lib/api/errors';
import { parseGithubUrl, githubCommitUrl } from '@/lib/github/links';
import { AnalysisProgress } from '@/components/repositories/AnalysisProgress';
import { formatDateTime, shortSha } from '@/lib/utils';

export default function RepositoriesPage() {
  const qc = useQueryClient();
  const repos = useQuery({ queryKey: qk.repositories, queryFn: () => endpoints.repositories() });
  const [url, setUrl] = useState('');
  const [fieldError, setFieldError] = useState<string | null>(null);
  const [jobId, setJobId] = useState<string | null>(null);

  const importRepo = useMutation({
    mutationFn: (u: string) => endpoints.importRepository(u, crypto.randomUUID()),
    onSuccess: (job) => {
      setJobId(job.job_id);
      setUrl('');
      qc.invalidateQueries({ queryKey: qk.repositories });
    },
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    const parsed = parseGithubUrl(url);
    if (!parsed) return setFieldError('Enter a public repository URL like https://github.com/owner/repo.');
    setFieldError(null);
    importRepo.mutate(`https://github.com/${parsed.owner}/${parsed.repo}`);
  }

  return (
    <div className="page">
      <PageHeader eyebrow="Evidence sources" title="Repositories" description="Import a public GitHub repository. SkillVault pins the latest commit, reads the code and links every competency claim to files and lines." />

      <section aria-labelledby="import-h" className="grid-12 mt-10 gap-y-6">
        <div className="col-span-4 md:col-span-8 lg:col-span-7">
          <SectionHeader id="import-h" title="Import a repository" />
          <form onSubmit={submit} noValidate className="mt-5 flex flex-col gap-3 md:flex-row md:items-start">
            <FormField label="GitHub repository URL" error={fieldError ?? (importRepo.isError ? errorMessage(importRepo.error) : null)} className="flex-1">
              <Input type="url" inputMode="url" placeholder="https://github.com/owner/repo" className="font-mono text-sm" value={url} onChange={(e) => setUrl(e.target.value)} />
            </FormField>
            <Button type="submit" className="md:mt-[1.75rem]" pending={importRepo.isPending} pendingLabel="Importing…" disabled={!url.trim()}>Import and analyse</Button>
          </form>
        </div>
        <div className="col-span-4 md:col-span-8 lg:col-span-5">
          {jobId && <AnalysisProgress jobId={jobId} onDone={() => qc.invalidateQueries({ queryKey: qk.repositories })} />}
        </div>
      </section>

      <section aria-labelledby="list-h" className="mt-14">
        <SectionHeader id="list-h" title="Imported" description={repos.data ? `${repos.data.items.length} repositor${repos.data.items.length === 1 ? 'y' : 'ies'}` : undefined} />
        {repos.isLoading ? <SkeletonRows label="Loading repositories" /> : repos.isError ? <ErrorState className="mt-4" error={repos.error} onRetry={() => repos.refetch()} /> : repos.data!.items.length === 0 ? (
          <EmptyState title="No repositories yet">Import one above. Analysis usually takes a few minutes; you can leave this page and come back.</EmptyState>
        ) : (
          <Table caption="Imported repositories">
            <THead><tr><TH>Repository</TH><TH>Status</TH><TH>Commit</TH><TH className="text-right">Competencies</TH><TH>Updated</TH></tr></THead>
            <TBody>
              {repos.data!.items.map((r) => {
                const commit = githubCommitUrl(r.github_owner, r.github_repo, r.latest_commit_sha);
                return (
                  <TR key={r.repository_id}>
                    <TD><Link className="font-medium hover:text-accent hover:underline" href={`/repositories/${encodeURIComponent(r.repository_id)}`}>{r.github_owner}/{r.github_repo}</Link></TD>
                    <TD><StatusIndicator status={r.status} /></TD>
                    <TD className="font-mono text-[0.8125rem]">{commit ? <a className="hover:text-accent hover:underline" href={commit} target="_blank" rel="noopener noreferrer">{shortSha(r.latest_commit_sha)}</a> : '—'}</TD>
                    <TD className="num text-right">{r.competency_count ?? 0}</TD>
                    <TD className="whitespace-nowrap text-muted">{formatDateTime(r.updated_at)}</TD>
                  </TR>
                );
              })}
            </TBody>
          </Table>
        )}
      </section>
    </div>
  );
}
