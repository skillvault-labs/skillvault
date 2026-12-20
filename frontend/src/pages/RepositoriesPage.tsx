import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowRight, FolderGit2, Trash2 } from 'lucide-react';
import { AppShell } from '../components/AppShell';
import { EmptyState, LoadingLine, NoticeBanner, PageHeader, StatusBadge } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { formatRelativeDate, makeIdempotencyKey, parseGitHubRepoUrl } from '../lib/validation';

export function RepositoriesPage() {
  const { api } = useAuth();
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const [repoUrl, setRepoUrl] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [statusNotice, setStatusNotice] = useState<string | null>(null);

  const reposQuery = useQuery({
    queryKey: ['repositories'],
    queryFn: ({ signal }) => api.listRepositories(50, undefined, signal),
    refetchInterval: (query) => {
      const items = query.state.data?.items ?? [];
      return items.some((r) => r.status === 'pending' || r.status === 'analyzing') ? 4000 : false;
    },
  });

  const importMutation = useMutation({
    mutationFn: (canonicalUrl: string) =>
      api.importRepository({ repository_url: canonicalUrl }, makeIdempotencyKey('import')),
    onSuccess: async (data) => {
      setRepoUrl('');
      setFormError(null);
      setStatusNotice(`Queued analysis job ${data.job_id.slice(0, 8)}…`);
      await queryClient.invalidateQueries({ queryKey: ['repositories'] });
      await queryClient.invalidateQueries({ queryKey: ['jobs'] });
      navigate(`/repositories/${data.repository_id}`);
    },
    onError: (err) => {
      setFormError(err instanceof Error ? err.message : 'Repository import failed.');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (repositoryId: string) => api.deleteRepository(repositoryId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['repositories'] });
    },
  });

  function handleImport(event: FormEvent) {
    event.preventDefault();
    setFormError(null);
    setStatusNotice(null);

    const parsed = parseGitHubRepoUrl(repoUrl);
    if (!parsed.valid) {
      setFormError(parsed.error);
      return;
    }
    importMutation.mutate(parsed.canonicalUrl);
  }

  const repos = reposQuery.data?.items ?? [];

  return (
    <AppShell>
      <PageHeader
        eyebrow="Repository Intelligence"
        title="Repositories"
        description="Import a public GitHub repository to create a pinned commit snapshot and run asynchronous Strands analysis on the AWS backend."
      />

      {/* Import Form */}
      <section aria-labelledby="import-repo-title" className="mb-8 rounded-sm border border-[#E4E2DC] bg-white p-6">
        <h2 id="import-repo-title" className="text-sm font-semibold">Import public GitHub repository</h2>
        <p className="mt-1 text-xs text-[#737373]">
          Public repositories only. Up to 5 eligible source files are inspected per pinned commit snapshot. Repository-level evidence remains provisional until defended.
        </p>

        <form onSubmit={handleImport} noValidate className="mt-4 flex flex-col gap-3 sm:flex-row">
          <label htmlFor="repo-url-input" className="sr-only">
            GitHub repository URL
          </label>
          <input
            id="repo-url-input"
            type="url"
            value={repoUrl}
            onChange={(e) => setRepoUrl(e.target.value)}
            placeholder="https://github.com/owner/repository"
            disabled={importMutation.isPending}
            className="flex-1 rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3.5 py-2.5 text-sm text-[#171717] focus:border-[#2447D5] focus:bg-white"
          />
          <button
            type="submit"
            disabled={importMutation.isPending}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-sm bg-[#2447D5] px-5 py-2.5 text-sm font-medium text-white hover:bg-[#1C39B0] disabled:opacity-50"
          >
            {importMutation.isPending ? 'Importing…' : 'Import & analyze'}
          </button>
        </form>

        {formError && (
          <div className="mt-4">
            <NoticeBanner tone="error">{formError}</NoticeBanner>
          </div>
        )}
        {statusNotice && (
          <div className="mt-4">
            <NoticeBanner tone="success">{statusNotice}</NoticeBanner>
          </div>
        )}
      </section>

      {reposQuery.error && (
        <div className="mb-6">
          <NoticeBanner tone="error" title="Unable to load repositories">
            {reposQuery.error instanceof Error ? reposQuery.error.message : 'Backend unavailable.'}
          </NoticeBanner>
        </div>
      )}

      {reposQuery.isLoading ? (
        <LoadingLine label="Loading repositories…" />
      ) : repos.length === 0 ? (
        <EmptyState
          icon={<FolderGit2 className="h-5 w-5" aria-hidden="true" />}
          title="No repositories yet"
          description="Paste a public GitHub URL above to begin asynchronous commit-pinned analysis."
        />
      ) : (
        <section aria-label="Imported repositories" className="rounded-sm border border-[#E4E2DC] bg-white">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[#E4E2DC] bg-[#F7F6F2] text-[11px] uppercase tracking-[0.08em] text-[#737373]">
                <tr>
                  <th className="px-6 py-3 font-medium">Repository</th>
                  <th className="px-6 py-3 font-medium">Status</th>
                  <th className="px-6 py-3 font-medium">Commit</th>
                  <th className="px-6 py-3 text-right font-medium">Competencies</th>
                  <th className="px-6 py-3 text-right font-medium">Score</th>
                  <th className="px-6 py-3 font-medium">Updated</th>
                  <th className="px-6 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E4E2DC]">
                {repos.map((repo) => (
                  <tr key={repo.repository_id}>
                    <td className="px-6 py-4">
                      <Link
                        to={`/repositories/${repo.repository_id}`}
                        className="font-medium text-[#171717] hover:text-[#2447D5]"
                      >
                        {repo.github_owner}/{repo.github_repo}
                      </Link>
                      <p className="mt-0.5 text-xs text-[#737373]">Branch: {repo.default_branch}</p>
                    </td>
                    <td className="px-6 py-4">
                      <StatusBadge status={repo.status} />
                    </td>
                    <td className="px-6 py-4 font-mono text-xs text-[#525252]">
                      {repo.latest_commit_sha ? repo.latest_commit_sha.slice(0, 10) : '—'}
                    </td>
                    <td className="px-6 py-4 text-right font-mono tabular-nums text-[#525252]">
                      {repo.competency_count}
                    </td>
                    <td className="px-6 py-4 text-right font-mono tabular-nums text-[#171717]">
                      {repo.status === 'analyzed' ? repo.overall_score.toFixed(1) : '—'}
                    </td>
                    <td className="px-6 py-4 text-xs text-[#737373]">
                      {formatRelativeDate(repo.updated_at)}
                    </td>
                    <td className="px-6 py-4 text-right">
                      <div className="inline-flex items-center gap-3">
                        <Link
                          to={`/repositories/${repo.repository_id}`}
                          className="inline-flex items-center gap-1 text-xs font-medium text-[#2447D5] hover:underline"
                        >
                          <span>Inspect</span>
                          <ArrowRight className="h-3 w-3" aria-hidden="true" />
                        </Link>
                        <button
                          type="button"
                          onClick={() => deleteMutation.mutate(repo.repository_id)}
                          disabled={deleteMutation.isPending}
                          aria-label={`Delete ${repo.github_owner}/${repo.github_repo}`}
                          className="text-[#737373] hover:text-[#991B1B] disabled:opacity-50"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </AppShell>
  );
}
