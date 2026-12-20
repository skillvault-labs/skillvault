import { useMemo, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AppShell } from '../components/AppShell';
import { EmptyState, LoadingLine, NoticeBanner, PageHeader, StatusBadge } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { InterviewWorkspace } from '../../components/verification/InterviewWorkspace';
import type { EvidenceReference, VerificationQuestion, VerificationResult } from '../../types/verification';
import type { InterviewSession } from '../types/api';
import { formatRelativeDate } from '../lib/validation';

function buildEvidenceForSkill(
  evidence: Array<{
    file_path: string;
    start_line: number;
    end_line: number;
    description: string;
    attribution_status: string;
  }>,
): EvidenceReference[] {
  return evidence.map((ev) => ({
    file_path: ev.file_path,
    start_line: ev.start_line,
    end_line: ev.end_line,
    description: ev.description,
    attribution_status:
      ev.attribution_status === 'individual' ||
      ev.attribution_status === 'team' ||
      ev.attribution_status === 'known' ||
      ev.attribution_status === 'provisional' ||
      ev.attribution_status === 'commit-verified'
        ? ev.attribution_status
        : 'unknown',
  }));
}

export function InterviewsPage() {
  const { api } = useAuth();
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const initialRepoId = searchParams.get('repositoryId') ?? '';

  const [selectedRepoId, setSelectedRepoId] = useState(initialRepoId);
  const [skillsInput, setSkillsInput] = useState('');
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [integrationNotice, setIntegrationNotice] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const reposQuery = useQuery({
    queryKey: ['repositories'],
    queryFn: ({ signal }) => api.listRepositories(50, undefined, signal),
  });

  const skillsQuery = useQuery({
    queryKey: ['competencies'],
    queryFn: ({ signal }) => api.listCompetencies(undefined, 100, undefined, signal),
  });

  const interviewsQuery = useQuery({
    queryKey: ['interviews'],
    queryFn: ({ signal }) => api.listInterviews(25, undefined, signal),
  });

  const activeSessionQuery = useQuery({
    queryKey: ['interview', activeSessionId],
    queryFn: ({ signal }) => api.getInterview(activeSessionId!, signal),
    enabled: Boolean(activeSessionId),
  });

  const startMutation = useMutation({
    mutationFn: ({ repositoryId, targetSkills }: { repositoryId: string; targetSkills: string[] }) =>
      api.startInterview({ repository_id: repositoryId, target_skills: targetSkills }),
    onSuccess: async (session) => {
      setActiveSessionId(session.interview_id);
      setFormError(null);
      setIntegrationNotice(null);
      await queryClient.invalidateQueries({ queryKey: ['interviews'] });
    },
    onError: (err) => {
      setFormError(err instanceof Error ? err.message : 'Unable to start interview.');
    },
  });

  function handleStart(event: FormEvent) {
    event.preventDefault();
    setFormError(null);
    if (!selectedRepoId) {
      setFormError('Select an imported repository to start a project defence.');
      return;
    }
    const targetSkills = skillsInput
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    startMutation.mutate({ repositoryId: selectedRepoId, targetSkills });
  }

  const activeSession: InterviewSession | undefined = activeSessionQuery.data;

  const currentQuestion: VerificationQuestion | null = useMemo(() => {
    if (!activeSession || activeSession.turns.length === 0) return null;
    const latestTurn = activeSession.turns[activeSession.turns.length - 1];
    const repoComps = (skillsQuery.data?.items ?? []).filter(
      (c) => c.repository_id === activeSession.repository_id,
    );
    const evidence = buildEvidenceForSkill(repoComps.flatMap((c) => c.evidence).slice(0, 6));
    return {
      question_id: `${activeSession.interview_id}:turn:${latestTurn.turn_number}`,
      skill_id: activeSession.target_skills[0] ?? 'repository-architecture',
      prompt: latestTurn.question,
      sequence: latestTurn.turn_number,
      difficulty: 'intermediate',
      evidence,
    };
  }, [activeSession, skillsQuery.data]);

  async function handleAnswerSubmit(
    _questionId: string,
    answer: string,
  ): Promise<{ feedback: VerificationResult; nextQuestion: VerificationQuestion | null }> {
    if (!activeSession) {
      throw new Error('No active interview session.');
    }
    const updated = await api.respondToInterview(activeSession.interview_id, { answer });
    await queryClient.invalidateQueries({ queryKey: ['interview', activeSession.interview_id] });
    await queryClient.invalidateQueries({ queryKey: ['interviews'] });

    const latestTurn = updated.turns[updated.turns.length - 1];
    if (latestTurn && typeof latestTurn.score === 'number') {
      const repoComps = (skillsQuery.data?.items ?? []).filter(
        (c) => c.repository_id === updated.repository_id,
      );
      const evidence = buildEvidenceForSkill(repoComps.flatMap((c) => c.evidence).slice(0, 6));
      return {
        feedback: {
          score: latestTurn.score,
          summary: latestTurn.feedback ?? 'Evaluation recorded.',
          criterion_scores: {},
          review_required: false,
        },
        nextQuestion:
          updated.status === 'completed'
            ? null
            : {
                question_id: `${updated.interview_id}:turn:${latestTurn.turn_number}`,
                skill_id: updated.target_skills[0] ?? 'repository-architecture',
                prompt: latestTurn.question,
                sequence: latestTurn.turn_number,
                difficulty: 'intermediate',
                evidence,
              },
      };
    }

    setIntegrationNotice(
      'Your answer was saved and an INTERVIEW_EVALUATION job was enqueued on SQS. The backend private-session verification worker handler is not yet wired on this branch, so automated scoring and adaptive follow-up generation remain pending.',
    );
    throw new Error('Answer saved; awaiting backend verification worker integration.');
  }

  const repos = reposQuery.data?.items ?? [];
  const interviews = interviewsQuery.data?.items ?? [];

  return (
    <AppShell>
      <PageHeader
        eyebrow="Adaptive Project Defence"
        title="Project defence interviews"
        description="Defend your implementation decisions using questions grounded in your imported repository."
      />

      <div className="mb-6">
        <NoticeBanner tone="warning" title="Backend integration status">
          Interview creation, turn persistence, and SQS job enqueueing use the live canonical API (<code>/api/v1/interviews</code>). Per <code>docs/release-readiness.md</code>, the private-session <code>VerificationJobHandlers</code> worker is not yet registered, so SkillVault will not simulate verification scores or pass results.
        </NoticeBanner>
      </div>

      {/* Start New Interview */}
      <section aria-labelledby="start-interview-title" className="mb-8 rounded-sm border border-[#E4E2DC] bg-white p-6">
        <h2 id="start-interview-title" className="text-sm font-semibold">Start a new defence session</h2>
        <form onSubmit={handleStart} className="mt-4 grid gap-4 md:grid-cols-[1fr_1fr_auto] md:items-end">
          <div>
            <label htmlFor="interview-repo" className="block text-xs font-medium text-[#525252]">
              Repository
            </label>
            <select
              id="interview-repo"
              value={selectedRepoId}
              onChange={(e) => setSelectedRepoId(e.target.value)}
              className="mt-1.5 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2.5 text-sm focus:border-[#2447D5] focus:bg-white"
            >
              <option value="">Select a repository…</option>
              {repos.map((repo) => (
                <option key={repo.repository_id} value={repo.repository_id}>
                  {repo.github_owner}/{repo.github_repo} ({repo.status})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="interview-skills" className="block text-xs font-medium text-[#525252]">
              Target skills (comma-separated, optional)
            </label>
            <input
              id="interview-skills"
              type="text"
              value={skillsInput}
              onChange={(e) => setSkillsInput(e.target.value)}
              placeholder="e.g. FastAPI, DynamoDB, async workers"
              className="mt-1.5 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2.5 text-sm focus:border-[#2447D5] focus:bg-white"
            />
          </div>

          <button
            type="submit"
            disabled={startMutation.isPending}
            className="rounded-sm bg-[#2447D5] px-5 py-2.5 text-sm font-medium text-white hover:bg-[#1C39B0] disabled:opacity-50"
          >
            {startMutation.isPending ? 'Starting…' : 'Start interview'}
          </button>
        </form>

        {formError && (
          <div className="mt-4">
            <NoticeBanner tone="error">{formError}</NoticeBanner>
          </div>
        )}
      </section>

      {integrationNotice && (
        <div className="mb-6">
          <NoticeBanner tone="info" title="Submission saved — evaluation pending">
            {integrationNotice}
          </NoticeBanner>
        </div>
      )}

      {/* Active Interview Workspace (Ankita's preserved component) */}
      {activeSessionId && activeSessionQuery.isLoading && <LoadingLine label="Loading interview session…" />}
      {activeSession && currentQuestion && (
        <div className="mb-10 rounded-sm border border-[#E4E2DC] bg-white p-6 sm:p-8">
          <div className="mb-6 flex items-center justify-between border-b border-[#E4E2DC] pb-4">
            <div className="flex items-center gap-3">
              <StatusBadge status={activeSession.status} />
              <span className="font-mono text-xs text-[#737373]">{activeSession.interview_id}</span>
            </div>
            <button
              type="button"
              onClick={() => setActiveSessionId(null)}
              className="text-xs font-medium text-[#525252] hover:text-[#171717]"
            >
              Close session
            </button>
          </div>
          <InterviewWorkspace
            key={activeSession.interview_id}
            question={currentQuestion}
            totalQuestions={Math.max(4, activeSession.turns.length)}
            onSubmit={handleAnswerSubmit}
          />
        </div>
      )}

      {/* Past Sessions */}
      <section aria-labelledby="sessions-title">
        <h2 id="sessions-title" className="mb-4 text-sm font-semibold">Previous defence sessions</h2>
        {interviewsQuery.isLoading ? (
          <LoadingLine label="Loading sessions…" />
        ) : interviews.length === 0 ? (
          <EmptyState
            title="No interview sessions yet"
            description="Select an imported repository above to initiate your first adaptive project defence."
          />
        ) : (
          <div className="rounded-sm border border-[#E4E2DC] bg-white">
            <ul className="divide-y divide-[#E4E2DC]">
              {interviews.map((session) => (
                <li key={session.interview_id} className="flex flex-wrap items-center justify-between gap-4 px-6 py-4">
                  <div>
                    <p className="text-sm font-medium text-[#171717]">
                      {session.target_skills.length > 0 ? session.target_skills.join(', ') : 'General architecture defence'}
                    </p>
                    <p className="mt-0.5 text-xs text-[#737373]">
                      {session.turns.length} turn(s) · Updated {formatRelativeDate(session.updated_at)}
                    </p>
                  </div>
                  <div className="flex items-center gap-4">
                    <StatusBadge status={session.status} />
                    <button
                      type="button"
                      onClick={() => setActiveSessionId(session.interview_id)}
                      className="text-xs font-medium text-[#2447D5] hover:underline"
                    >
                      Open
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>
    </AppShell>
  );
}
