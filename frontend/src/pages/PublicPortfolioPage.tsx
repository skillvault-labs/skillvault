import { Link, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ExternalLink } from 'lucide-react';
import { BrandMark, LoadingLine, NoticeBanner, StatusBadge } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { formatRelativeDate } from '../lib/validation';

export function PublicPortfolioPage() {
  const { shareToken, username } = useParams();
  const { api } = useAuth();

  const query = useQuery({
    queryKey: ['publicPortfolio', shareToken ?? username],
    queryFn: ({ signal }) =>
      shareToken
        ? api.getPublicPortfolio(shareToken, signal)
        : api.getPublishedPortfolioByUsername(username ?? '', signal),
    enabled: Boolean(shareToken || username),
    retry: false,
  });

  return (
    <div className="min-h-screen bg-[#F7F6F2] text-[#171717]">
      <header className="border-b border-[#E4E2DC]">
        <div className="mx-auto flex h-16 max-w-5xl items-center justify-between px-4 sm:px-8">
          <Link to="/" aria-label="SkillVault Home">
            <BrandMark />
          </Link>
          <span className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#737373]">
            Read-only portfolio
          </span>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-4 py-12 sm:px-8">
        {query.isLoading && <LoadingLine label="Loading shared portfolio…" />}

        {query.error && (
          <NoticeBanner tone="error" title="Portfolio unavailable">
            This shared portfolio link is invalid, expired, or has been revoked.
          </NoticeBanner>
        )}

        {query.data && (
          <div className="space-y-10">
            <header className="border-b border-[#E4E2DC] pb-8">
              <p className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#737373]">
                Scope: {query.data.scope.replace(/_/g, ' ')}
              </p>
              <h1 className="mt-2 text-3xl font-semibold tracking-tight">
                {query.data.display_name || 'SkillVault Candidate'}
              </h1>
              {query.data.headline && <p className="mt-2 text-base text-[#525252]">{query.data.headline}</p>}
              {query.data.github_username && (
                <a
                  href={`https://github.com/${encodeURIComponent(query.data.github_username)}`}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-[#2447D5] hover:underline"
                >
                  <span>github.com/{query.data.github_username}</span>
                  <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                </a>
              )}
            </header>

            <section className="grid gap-px border border-[#E4E2DC] bg-[#E4E2DC] sm:grid-cols-3">
              <div className="bg-white p-6">
                <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Overall score</p>
                <p className="mt-2 font-mono text-3xl font-semibold tabular-nums">
                  {query.data.overall_score.toFixed(1)}
                </p>
                <p className="mt-1 text-xs text-[#2447D5]">{query.data.overall_proficiency}</p>
              </div>
              <div className="bg-white p-6">
                <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Competencies</p>
                <p className="mt-2 font-mono text-3xl font-semibold tabular-nums">
                  {query.data.competencies.length}
                </p>
                <p className="mt-1 text-xs text-[#737373]">Included in this scope</p>
              </div>
              <div className="bg-white p-6">
                <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Generated</p>
                <p className="mt-2 text-sm text-[#171717]">{formatRelativeDate(query.data.generated_at)}</p>
                <p className="mt-1 text-xs text-[#737373]">Server-verified snapshot</p>
              </div>
            </section>

            {query.data.competencies.length > 0 && (
              <section>
                <h2 className="mb-4 text-lg font-semibold">Competencies</h2>
                <div className="space-y-4">
                  {query.data.competencies.map((comp) => (
                    <article key={`${comp.repository_id}-${comp.skill_id}`} className="rounded-sm border border-[#E4E2DC] bg-white p-6">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2.5">
                          <h3 className="font-semibold">{comp.skill_name}</h3>
                          <StatusBadge status={comp.verification_status} />
                        </div>
                        <span className="font-mono text-sm tabular-nums text-[#525252]">
                          {comp.score.toFixed(1)} / 100
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-[#737373]">{comp.category}</p>
                    </article>
                  ))}
                </div>
              </section>
            )}

            {query.data.repositories.length > 0 && (
              <section>
                <h2 className="mb-4 text-lg font-semibold">Repositories</h2>
                <ul className="divide-y divide-[#E4E2DC] rounded-sm border border-[#E4E2DC] bg-white">
                  {query.data.repositories.map((repo) => (
                    <li key={repo.repository_id} className="flex items-center justify-between gap-4 px-6 py-4 text-sm">
                      <a
                        href={repo.repository_url}
                        target="_blank"
                        rel="noreferrer"
                        className="font-medium text-[#171717] hover:text-[#2447D5]"
                      >
                        {repo.github_owner}/{repo.github_repo}
                      </a>
                      <StatusBadge status={repo.status} />
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
