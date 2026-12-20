import { useMemo, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AppShell } from '../components/AppShell';
import { EmptyState, LoadingLine, NoticeBanner, PageHeader, StatusBadge } from '../components/ui';
import { useAuth } from '../context/AuthContext';
import { PracticalAssessment } from '../../components/verification/PracticalAssessment';
import { VerificationFeedback } from '../../components/verification/VerificationFeedback';
import type { PracticalQuestion, VerificationResult } from '../../types/verification';
import type { AssessmentRecord } from '../types/api';
import { formatRelativeDate } from '../lib/validation';

export function AssessmentsPage() {
  const { api } = useAuth();
  const queryClient = useQueryClient();

  const [skillName, setSkillName] = useState('');
  const [difficulty, setDifficulty] = useState<'foundational' | 'intermediate' | 'proficient' | 'advanced'>('intermediate');
  const [repositoryId, setRepositoryId] = useState('');
  const [activeAssessmentId, setActiveAssessmentId] = useState<string | null>(null);
  const [submissionNotice, setSubmissionNotice] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const reposQuery = useQuery({
    queryKey: ['repositories'],
    queryFn: ({ signal }) => api.listRepositories(50, undefined, signal),
  });

  const skillsQuery = useQuery({
    queryKey: ['competencies'],
    queryFn: ({ signal }) => api.listCompetencies(undefined, 100, undefined, signal),
  });

  const assessmentsQuery = useQuery({
    queryKey: ['assessments'],
    queryFn: ({ signal }) => api.listAssessments(25, undefined, signal),
  });

  const activeQuery = useQuery({
    queryKey: ['assessment', activeAssessmentId],
    queryFn: ({ signal }) => api.getAssessment(activeAssessmentId!, signal),
    enabled: Boolean(activeAssessmentId),
  });

  const createMutation = useMutation({
    mutationFn: () => {
      const cleanName = skillName.trim();
      const skillId = cleanName.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'skill';
      return api.createAssessment({
        skill_id: skillId,
        skill_name: cleanName,
        repository_id: repositoryId || undefined,
        difficulty,
      });
    },
    onSuccess: async (created) => {
      setSkillName('');
      setFormError(null);
      setSubmissionNotice(null);
      setActiveAssessmentId(created.assessment_id);
      await queryClient.invalidateQueries({ queryKey: ['assessments'] });
    },
    onError: (err) => {
      setFormError(err instanceof Error ? err.message : 'Unable to create assessment.');
    },
  });

  function handleCreate(event: FormEvent) {
    event.preventDefault();
    setFormError(null);
    if (!skillName.trim()) {
      setFormError('Enter a skill name to start a practical assessment.');
      return;
    }
    createMutation.mutate();
  }

  const activeAssessment: AssessmentRecord | undefined = activeQuery.data;

  const practicalQuestion: PracticalQuestion | null = useMemo(() => {
    if (!activeAssessment) return null;
    const matchedComps = (skillsQuery.data?.items ?? []).filter(
      (c) =>
        c.skill_id === activeAssessment.skill_id ||
        (activeAssessment.repository_id && c.repository_id === activeAssessment.repository_id),
    );
    const evidence = matchedComps
      .flatMap((c) => c.evidence)
      .slice(0, 5)
      .map((ev) => ({
        file_path: ev.file_path,
        start_line: ev.start_line,
        end_line: ev.end_line,
        description: ev.description,
        attribution_status: 'unknown' as const,
      }));
    const mappedDifficulty =
      activeAssessment.difficulty === 'foundational' || activeAssessment.difficulty === 'advanced'
        ? activeAssessment.difficulty
        : 'intermediate';
    return {
      question_id: activeAssessment.assessment_id,
      skill_id: activeAssessment.skill_id,
      prompt: activeAssessment.prompt,
      sequence: 1,
      difficulty: mappedDifficulty,
      submission_format: 'code',
      evaluation_method: 'ai_static_review',
      evidence,
    };
  }, [activeAssessment, skillsQuery.data]);

  async function handleSubmit(_assessmentId: string, answer: string): Promise<VerificationResult> {
    if (!activeAssessment) {
      throw new Error('No active assessment selected.');
    }
    const updated = await api.submitAssessment(activeAssessment.assessment_id, {
      answer_text: answer,
      code_snippet: answer,
    });
    await queryClient.invalidateQueries({ queryKey: ['assessment', activeAssessment.assessment_id] });
    await queryClient.invalidateQueries({ queryKey: ['assessments'] });

    if (updated.result) {
      return {
        score: updated.result.score,
        summary: updated.result.feedback || 'Rubric evaluation completed.',
        criterion_scores: updated.result.rubric_scores ?? {},
        review_required: false,
      };
    }

    setSubmissionNotice(
      'Your submission was saved and an ASSESSMENT_EVALUATION job was enqueued. Automated rubric grading requires registering the backend verification worker handler; no synthetic score is shown.',
    );
    throw new Error('Submission saved; awaiting backend verification worker evaluation.');
  }

  const repos = reposQuery.data?.items ?? [];
  const assessments = assessmentsQuery.data?.items ?? [];

  return (
    <AppShell>
      <PageHeader
        eyebrow="Practical Verification"
        title="Practical assessments"
        description="Submit code or technical explanations for static rubric review. Untrusted submitted code is never executed in the browser or backend."
      />

      {/* Create Assessment */}
      <section aria-labelledby="create-assessment-title" className="mb-8 rounded-sm border border-[#E4E2DC] bg-white p-6">
        <h2 id="create-assessment-title" className="text-sm font-semibold">Start a practical assessment</h2>
        <form onSubmit={handleCreate} className="mt-4 grid gap-4 md:grid-cols-[1.2fr_1fr_180px_auto] md:items-end">
          <div>
            <label htmlFor="assessment-skill" className="block text-xs font-medium text-[#525252]">
              Skill name
            </label>
            <input
              id="assessment-skill"
              type="text"
              value={skillName}
              onChange={(e) => setSkillName(e.target.value)}
              placeholder="e.g. API Security & Validation"
              className="mt-1.5 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2.5 text-sm focus:border-[#2447D5] focus:bg-white"
            />
          </div>

          <div>
            <label htmlFor="assessment-repo" className="block text-xs font-medium text-[#525252]">
              Linked repository (optional)
            </label>
            <select
              id="assessment-repo"
              value={repositoryId}
              onChange={(e) => setRepositoryId(e.target.value)}
              className="mt-1.5 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2.5 text-sm focus:border-[#2447D5] focus:bg-white"
            >
              <option value="">None</option>
              {repos.map((r) => (
                <option key={r.repository_id} value={r.repository_id}>
                  {r.github_owner}/{r.github_repo}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="assessment-difficulty" className="block text-xs font-medium text-[#525252]">
              Difficulty
            </label>
            <select
              id="assessment-difficulty"
              value={difficulty}
              onChange={(e) =>
                setDifficulty(e.target.value as 'foundational' | 'intermediate' | 'proficient' | 'advanced')
              }
              className="mt-1.5 w-full rounded-sm border border-[#E4E2DC] bg-[#F7F6F2]/50 px-3 py-2.5 text-sm focus:border-[#2447D5] focus:bg-white"
            >
              <option value="foundational">Foundational</option>
              <option value="intermediate">Intermediate</option>
              <option value="proficient">Proficient</option>
              <option value="advanced">Advanced</option>
            </select>
          </div>

          <button
            type="submit"
            disabled={createMutation.isPending}
            className="rounded-sm bg-[#2447D5] px-5 py-2.5 text-sm font-medium text-white hover:bg-[#1C39B0] disabled:opacity-50"
          >
            {createMutation.isPending ? 'Creating…' : 'Create'}
          </button>
        </form>

        {formError && (
          <div className="mt-4">
            <NoticeBanner tone="error">{formError}</NoticeBanner>
          </div>
        )}
      </section>

      {submissionNotice && (
        <div className="mb-6">
          <NoticeBanner tone="info" title="Submission saved — evaluation queued">
            {submissionNotice}
          </NoticeBanner>
        </div>
      )}

      {/* Active Assessment (Ankita's preserved PracticalAssessment & VerificationFeedback components) */}
      {activeAssessmentId && activeQuery.isLoading && <LoadingLine label="Loading assessment…" />}
      {activeAssessment && practicalQuestion && (
        <div className="mb-10 rounded-sm border border-[#E4E2DC] bg-white p-6 sm:p-8">
          <div className="mb-6 flex items-center justify-between border-b border-[#E4E2DC] pb-4">
            <div className="flex items-center gap-3">
              <StatusBadge status={activeAssessment.status} />
              <span className="text-sm font-medium">{activeAssessment.skill_name}</span>
            </div>
            <button
              type="button"
              onClick={() => setActiveAssessmentId(null)}
              className="text-xs font-medium text-[#525252] hover:text-[#171717]"
            >
              Close
            </button>
          </div>

          {activeAssessment.result ? (
            <VerificationFeedback
              result={{
                score: activeAssessment.result.score,
                summary: activeAssessment.result.feedback || 'Evaluation completed.',
                criterion_scores: activeAssessment.result.rubric_scores ?? {},
                review_required: false,
              }}
            />
          ) : activeAssessment.status === 'submitted' || activeAssessment.status === 'evaluating' ? (
            <NoticeBanner tone="info" title="Awaiting static rubric evaluation">
              This submission was recorded at {formatRelativeDate(activeAssessment.submitted_at)}. Results will appear once the backend evaluation worker completes grading.
            </NoticeBanner>
          ) : (
            <PracticalAssessment
              key={activeAssessment.assessment_id}
              assessment={practicalQuestion}
              onSubmit={handleSubmit}
            />
          )}
        </div>
      )}

      {/* Assessment List */}
      <section aria-labelledby="assessments-list-title">
        <h2 id="assessments-list-title" className="mb-4 text-sm font-semibold">Assessment history</h2>
        {assessmentsQuery.isLoading ? (
          <LoadingLine label="Loading assessments…" />
        ) : assessments.length === 0 ? (
          <EmptyState
            title="No assessments started yet"
            description="Create a practical assessment above to evaluate your skills via static rubric review."
          />
        ) : (
          <div className="rounded-sm border border-[#E4E2DC] bg-white">
            <ul className="divide-y divide-[#E4E2DC]">
              {assessments.map((item) => (
                <li key={item.assessment_id} className="flex flex-wrap items-center justify-between gap-4 px-6 py-4">
                  <div>
                    <p className="text-sm font-medium text-[#171717]">{item.skill_name}</p>
                    <p className="mt-0.5 text-xs text-[#737373]">
                      {item.difficulty} · Updated {formatRelativeDate(item.updated_at)}
                    </p>
                  </div>
                  <div className="flex items-center gap-4">
                    {item.result && (
                      <span className="font-mono text-sm tabular-nums text-[#171717]">
                        {item.result.score.toFixed(1)}/100
                      </span>
                    )}
                    <StatusBadge status={item.status} />
                    <button
                      type="button"
                      onClick={() => setActiveAssessmentId(item.assessment_id)}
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
