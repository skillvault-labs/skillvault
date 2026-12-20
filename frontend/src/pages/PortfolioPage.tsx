import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Copy, ExternalLink, Link2, Trash2 } from 'lucide-react';
import { AppShell } from '../components/AppShell';
import { LoadingLine, NoticeBanner, PageHeader, StatusBadge } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import type { ShareLinkResponse, ShareScope } from '../types/api';
import { formatRelativeDate, isVerifiedStatus } from '../lib/validation';

export function PortfolioPage() {
  const { api } = useAuth();
  const queryClient = useQueryClient();

  const portfolioQuery = useQuery({
    queryKey: ['portfolio'],
    queryFn: ({ signal }) => api.getPortfolio(signal),
  });

  const shareLinksQuery = useQuery({
    queryKey: ['shareLinks'],
    queryFn: ({ signal }) => api.listShareLinks(signal),
  });

  const interviewsQuery = useQuery({
    queryKey: ['interviews'],
    queryFn: ({ signal }) => api.listInterviews(25, undefined, signal),
  });

  const assessmentsQuery = useQuery({
    queryKey: ['assessments'],
    queryFn: ({ signal }) => api.listAssessments(25, undefined, signal),
  });

  const [label, setLabel] = useState('Public Portfolio');
  const [scope, setScope] = useState<ShareScope>('verified_skills');
  const [expiresInDays, setExpiresInDays] = useState(30);
  const [createdShare, setCreatedShare] = useState<ShareLinkResponse | null>(null);
  const [shareError, setShareError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const [displayName, setDisplayName] = useState<string | null>(null);
  const [headline, setHeadline] = useState<string | null>(null);
  const [githubUsername, setGithubUsername] = useState<string | null>(null);
  const [profileMessage, setProfileMessage] = useState<string | null>(null);
  const [profileError, setProfileError] = useState<string | null>(null);

  const updateProfileMutation = useMutation({
    mutationFn: () =>
      api.updateMyProfile({
        display_name: displayName ?? portfolioQuery.data?.display_name ?? undefined,
        headline: headline ?? portfolioQuery.data?.headline ?? undefined,
        github_username: (githubUsername ?? portfolioQuery.data?.github_username) || undefined,
      }),
    onSuccess: async () => {
      setProfileError(null);
      setProfileMessage('Profile updated.');
      await queryClient.invalidateQueries({ queryKey: ['portfolio'] });
    },
    onError: (err) => {
      setProfileMessage(null);
      setProfileError(err instanceof Error ? err.message : 'Unable to update profile.');
    },
  });

  const createShareMutation = useMutation({
    mutationFn: () =>
      api.createShareLink({
        label: label.trim() || 'Public Portfolio',
        scope,
        expires_in_days: expiresInDays,
      }),
    onSuccess: async (resp) => {
      setCreatedShare(resp);
      setShareError(null);
      setCopied(false);
      await queryClient.invalidateQueries({ queryKey: ['shareLinks'] });
    },
    onError: (err) => {
      setShareError(err instanceof Error ? err.message : 'Unable to create share link.');
    },
  });

  const revokeMutation = useMutation({
    mutationFn: (shareId: string) => api.revokeShareLink(shareId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['shareLinks'] });
    },
  });

  function handleProfileSubmit(event: FormEvent) {
    event.preventDefault();
    updateProfileMutation.mutate();
  }

  function handleShareSubmit(event: FormEvent) {
    event.preventDefault();
    createShareMutation.mutate();
  }

  async function copyShareUrl(url: string) {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  if (portfolioQuery.isLoading) {
    return (
      <AppShell>
        <LoadingLine label="Loading your portfolio…" />
      </AppShell>
    );
  }

  if (portfolioQuery.error || !portfolioQuery.data) {
    return (
      <AppShell>
        <PageHeader eyebrow="Portfolio" title="Portfolio" />
        <NoticeBanner tone="error" title="Could not load portfolio">
          {portfolioQuery.error instanceof Error ? portfolioQuery.error.message : 'Backend unavailable.'}
        </NoticeBanner>
      </AppShell>
    );
  }

  const portfolio = portfolioQuery.data;
  const shareLinks = shareLinksQuery.data ?? [];
  const interviews = interviewsQuery.data?.items ?? [];
  const assessments = assessmentsQuery.data?.items ?? [];

  const verifiedSkills = portfolio.competencies.filter((c) => isVerifiedStatus(c.verification_status));
  const provisionalSkills = portfolio.competencies.filter((c) => !isVerifiedStatus(c.verification_status));

  const frontendShareUrl = createdShare
    ? `${window.location.origin}/p/${encodeURIComponent(createdShare.token)}`
    : null;

  return (
    <AppShell>
      <PageHeader
        eyebrow="Evidence-Backed Portfolio"
        title="Portfolio & sharing"
        description="Manage your profile, inspect server-computed scores, and issue revocable read-only share links."
      />

      {/* Score Breakdown */}
      <section aria-label="Portfolio score breakdown" className="grid gap-px border border-[#E4E2DC] bg-[#E4E2DC] lg:grid-cols-[1.2fr_2fr]">
        <div className="bg-white p-6">
          <p className="text-[11px] font-medium uppercase tracking-[0.12em] text-[#737373]">Server-computed score</p>
          <p className="mt-2 font-mono text-4xl font-semibold tabular-nums text-[#171717]">
            {portfolio.overall_score.toFixed(1)}
          </p>
          <p className="mt-1 text-sm font-medium text-[#2447D5]">{portfolio.overall_proficiency}</p>
          <p className="mt-4 text-xs text-[#737373]">
            {portfolio.verified_competency_count} verified / {portfolio.total_competency_count} total competencies
          </p>
        </div>

        <dl className="grid divide-y divide-[#E4E2DC] bg-white sm:grid-cols-2 sm:divide-x sm:divide-y-0">
          {[
            ['Repository evidence (25%)', portfolio.score_breakdown.repository_evidence],
            ['Practical assessments (30%)', portfolio.score_breakdown.practical_assessments],
            ['Project defence (25%)', portfolio.score_breakdown.project_defence_interview],
            ['Individual contributions (10%)', portfolio.score_breakdown.individual_contributions],
            ['Engineering quality (10%)', portfolio.score_breakdown.engineering_quality],
          ].map(([labelText, value]) => (
            <div key={String(labelText)} className="flex items-center justify-between border-b border-[#E4E2DC] px-6 py-4 text-sm">
              <dt className="text-[#525252]">{labelText}</dt>
              <dd className="font-mono font-medium tabular-nums text-[#171717]">{Number(value).toFixed(1)}</dd>
            </div>
          ))}
        </dl>
      </section>

      <div className="mt-10 grid gap-8 lg:grid-cols-2">
        {/* Profile Editor */}
        <section aria-labelledby="profile-section-title" className="rounded-sm border border-[#E4E2DC] bg-white p-6">
          <h2 id="profile-section-title" className="text-sm font-semibold">Profile details</h2>
          <form onSubmit={handleProfileSubmit} className="mt-4 space-y-4">
            <div>
              <label htmlFor="profile-name" className="block text-xs font-medium text-[#525252]">Display name</label>
              <input
                id="profile-name"
                type="text"
                value={displayName ?? portfolio.display_name}
                onChange={(e) => setDisplayName(e.target.value)}
                className="mt-1 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2 text-sm focus:border-[#2447D5] focus:bg-white"
              />
            </div>
            <div>
              <label htmlFor="profile-headline" className="block text-xs font-medium text-[#525252]">Headline</label>
              <input
                id="profile-headline"
                type="text"
                value={headline ?? portfolio.headline}
                onChange={(e) => setHeadline(e.target.value)}
                className="mt-1 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2 text-sm focus:border-[#2447D5] focus:bg-white"
              />
            </div>
            <div>
              <label htmlFor="profile-github" className="block text-xs font-medium text-[#525252]">GitHub username</label>
              <input
                id="profile-github"
                type="text"
                value={githubUsername ?? portfolio.github_username ?? ''}
                onChange={(e) => setGithubUsername(e.target.value)}
                className="mt-1 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2 text-sm focus:border-[#2447D5] focus:bg-white"
              />
            </div>

            {profileError && <NoticeBanner tone="error">{profileError}</NoticeBanner>}
            {profileMessage && <NoticeBanner tone="success">{profileMessage}</NoticeBanner>}

            <button
              type="submit"
              disabled={updateProfileMutation.isPending}
              className="rounded-sm border border-[#171717] bg-white px-4 py-2 text-sm font-medium text-[#171717] hover:bg-[#F7F6F2] disabled:opacity-50"
            >
              {updateProfileMutation.isPending ? 'Saving…' : 'Save profile'}
            </button>
          </form>
        </section>

        {/* Share Link Management */}
        <section aria-labelledby="share-section-title" className="rounded-sm border border-[#E4E2DC] bg-white p-6">
          <h2 id="share-section-title" className="text-sm font-semibold">Generate shareable link</h2>
          <p className="mt-1 text-xs text-[#737373]">
            Tokens are hashed server-side and shown once. Public views never expose private answers, tokens, or raw source.
          </p>

          <form onSubmit={handleShareSubmit} className="mt-4 space-y-4">
            <div>
              <label htmlFor="share-label" className="block text-xs font-medium text-[#525252]">Link label</label>
              <input
                id="share-label"
                type="text"
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                className="mt-1 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2 text-sm focus:border-[#2447D5] focus:bg-white"
              />
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="share-scope" className="block text-xs font-medium text-[#525252]">Visibility scope</label>
                <select
                  id="share-scope"
                  value={scope}
                  onChange={(e) => setScope(e.target.value as ShareScope)}
                  className="mt-1 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2 text-sm focus:border-[#2447D5] focus:bg-white"
                >
                  <option value="summary">Summary only</option>
                  <option value="verified_skills">Verified skills</option>
                  <option value="full_public">Full public</option>
                </select>
              </div>
              <div>
                <label htmlFor="share-expiry" className="block text-xs font-medium text-[#525252]">Expires in (days)</label>
                <input
                  id="share-expiry"
                  type="number"
                  min={1}
                  max={365}
                  value={expiresInDays}
                  onChange={(e) => setExpiresInDays(Number(e.target.value) || 30)}
                  className="mt-1 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2 text-sm focus:border-[#2447D5] focus:bg-white"
                />
              </div>
            </div>

            {shareError && <NoticeBanner tone="error">{shareError}</NoticeBanner>}

            <button
              type="submit"
              disabled={createShareMutation.isPending}
              className="inline-flex items-center gap-2 rounded-sm bg-[#2447D5] px-4 py-2 text-sm font-medium text-white hover:bg-[#1C39B0] disabled:opacity-50"
            >
              <Link2 className="h-4 w-4" aria-hidden="true" />
              <span>{createShareMutation.isPending ? 'Creating…' : 'Create share link'}</span>
            </button>
          </form>

          {createdShare && frontendShareUrl && (
            <div className="mt-5 rounded-sm border border-[#166534]/30 bg-[#F0FDF4] p-4 text-sm">
              <p className="font-medium text-[#166534]">Share link created (copy now — shown once)</p>
              <div className="mt-2 flex items-center gap-2">
                <code className="flex-1 truncate rounded-sm border border-[#E4E2DC] bg-white px-2.5 py-1.5 text-xs text-[#171717]">
                  {frontendShareUrl}
                </code>
                <button
                  type="button"
                  onClick={() => copyShareUrl(frontendShareUrl)}
                  className="inline-flex items-center gap-1 rounded-sm border border-[#171717] bg-white px-2.5 py-1.5 text-xs font-medium text-[#171717]"
                >
                  <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{copied ? 'Copied' : 'Copy'}</span>
                </button>
              </div>
            </div>
          )}
        </section>
      </div>

      {/* Existing Share Links */}
      <section aria-labelledby="active-links-title" className="mt-10 rounded-sm border border-[#E4E2DC] bg-white">
        <div className="border-b border-[#E4E2DC] px-6 py-4">
          <h2 id="active-links-title" className="text-sm font-semibold">Share links</h2>
        </div>
        {shareLinks.length === 0 ? (
          <p className="px-6 py-6 text-sm text-[#737373]">No share links generated yet.</p>
        ) : (
          <ul className="divide-y divide-[#E4E2DC]">
            {shareLinks.map((link) => (
              <li key={link.share_id} className="flex flex-wrap items-center justify-between gap-4 px-6 py-4 text-sm">
                <div>
                  <p className="font-medium text-[#171717]">{link.label}</p>
                  <p className="mt-0.5 text-xs text-[#737373]">
                    Scope: {link.scope.replace(/_/g, ' ')} · Views: {link.access_count} · Expires {formatRelativeDate(link.expires_at)}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <StatusBadge status={link.revoked ? 'cancelled' : 'verified'} />
                  {!link.revoked && (
                    <button
                      type="button"
                      onClick={() => revokeMutation.mutate(link.share_id)}
                      disabled={revokeMutation.isPending}
                      aria-label={`Revoke share link ${link.label}`}
                      className="inline-flex items-center gap-1 text-xs font-medium text-[#991B1B] hover:underline disabled:opacity-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Revoke</span>
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Verified vs Provisional Competencies */}
      <div className="mt-10 grid gap-8 lg:grid-cols-2">
        <section className="rounded-sm border border-[#E4E2DC] bg-white p-6">
          <h2 className="text-sm font-semibold">Verified skills ({verifiedSkills.length})</h2>
          {verifiedSkills.length === 0 ? (
            <p className="mt-3 text-sm text-[#737373]">
              No skills have reached verified status yet. Complete a project defence and practical assessment.
            </p>
          ) : (
            <ul className="mt-4 divide-y divide-[#E4E2DC]">
              {verifiedSkills.map((comp) => (
                <li key={`${comp.repository_id}-${comp.skill_id}`} className="py-3 first:pt-0 last:pb-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-sm">{comp.skill_name}</span>
                    <StatusBadge status={comp.verification_status} />
                  </div>
                  <p className="mt-1 text-xs text-[#737373]">
                    {comp.evidence.length} evidence ref(s) · Score {comp.score.toFixed(1)}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-sm border border-[#E4E2DC] bg-white p-6">
          <h2 className="text-sm font-semibold">Provisional repository evidence ({provisionalSkills.length})</h2>
          {provisionalSkills.length === 0 ? (
            <p className="mt-3 text-sm text-[#737373]">No provisional skills recorded yet.</p>
          ) : (
            <ul className="mt-4 divide-y divide-[#E4E2DC]">
              {provisionalSkills.map((comp) => (
                <li key={`${comp.repository_id}-${comp.skill_id}`} className="py-3 first:pt-0 last:pb-0">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-sm">{comp.skill_name}</span>
                    <StatusBadge status={comp.verification_status} />
                  </div>
                  <p className="mt-1 text-xs text-[#737373]">
                    {comp.evidence.length} evidence ref(s) · Confidence {Math.round(comp.confidence * 100)}%
                  </p>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {/* Analyzed Repositories + Outcomes */}
      <section className="mt-10 rounded-sm border border-[#E4E2DC] bg-white p-6">
        <h2 className="text-sm font-semibold">Analyzed repositories &amp; verification outcomes</h2>
        <div className="mt-4 grid gap-6 md:grid-cols-3 text-sm">
          <div>
            <p className="text-xs uppercase tracking-[0.1em] text-[#737373]">Repositories ({portfolio.repositories.length})</p>
            <ul className="mt-2 space-y-2">
              {portfolio.repositories.map((repo) => (
                <li key={repo.repository_id}>
                  <Link
                    to={`/repositories/${repo.repository_id}`}
                    className="inline-flex items-center gap-1 font-medium text-[#171717] hover:text-[#2447D5]"
                  >
                    <span>{repo.github_owner}/{repo.github_repo}</span>
                    <ExternalLink className="h-3 w-3" aria-hidden="true" />
                  </Link>
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="text-xs uppercase tracking-[0.1em] text-[#737373]">Interviews ({interviews.length})</p>
            <ul className="mt-2 space-y-2">
              {interviews.slice(0, 5).map((item) => (
                <li key={item.interview_id} className="flex items-center justify-between gap-2">
                  <span className="truncate text-[#525252]">{item.target_skills[0] ?? 'Architecture defence'}</span>
                  <StatusBadge status={item.status} />
                </li>
              ))}
            </ul>
          </div>
          <div>
            <p className="text-xs uppercase tracking-[0.1em] text-[#737373]">Assessments ({assessments.length})</p>
            <ul className="mt-2 space-y-2">
              {assessments.slice(0, 5).map((item) => (
                <li key={item.assessment_id} className="flex items-center justify-between gap-2">
                  <span className="truncate text-[#525252]">{item.skill_name}</span>
                  <StatusBadge status={item.status} />
                </li>
              ))}
            </ul>
          </div>
        </div>
      </section>
    </AppShell>
  );
}
