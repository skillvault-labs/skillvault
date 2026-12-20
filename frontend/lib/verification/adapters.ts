import { endpoints } from '@/lib/api/endpoints';
import type { Assessment, Interview, InterviewTurn } from '@/lib/api/types';
import type { PracticalQuestion, VerificationQuestion, VerificationResult } from '@/types/verification';

/**
 * Adapters between the backend's async records and Ankita's components, which expect a
 * synchronous result from onSubmit. We submit, then poll the record until the evaluation lands.
 */
const POLL = [2000, 4000, 8000, 15000];
const MAX_WAIT_MS = 3 * 60_000;
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export class EvaluationPendingError extends Error {
  constructor() { super('Evaluation is still running. Your answer was saved; reload this page later to see feedback.'); }
}

async function pollUntil<T>(load: () => Promise<T>, done: (v: T) => boolean): Promise<T> {
  const start = Date.now();
  for (let i = 0; ; i++) {
    await sleep(POLL[Math.min(i, POLL.length - 1)]!);
    const v = await load();
    if (done(v)) return v;
    if (Date.now() - start > MAX_WAIT_MS) throw new EvaluationPendingError();
  }
}

export function turnToQuestion(interview: Interview, turn: InterviewTurn): VerificationQuestion {
  return {
    question_id: `${interview.interview_id}:${turn.turn_number}`,
    skill_id: interview.target_skills?.[0] ?? '',
    prompt: turn.question,
    sequence: turn.turn_number,
    difficulty: 'intermediate', // not provided by the API; see docs/frontend-integration-gaps.md
    // The API returns referenced file paths without line ranges, so no line numbers are invented.
    evidence: (turn.referenced_files ?? []).map((path) => ({ file_path: path, start_line: 0, end_line: 0, description: 'Referenced in this question', attribution_status: 'unknown' as const })),
  };
}

const turnResult = (t: InterviewTurn): VerificationResult => ({
  score: t.score ?? 0,
  summary: t.feedback ?? 'Evaluated.',
  criterion_scores: {},
});

export async function submitInterviewAnswer(interviewId: string, questionId: string, answer: string) {
  const turnNumber = Number(questionId.split(':').pop());
  const after = await endpoints.respondInterview(interviewId, answer);
  const evaluated = (s: Interview) => {
    const t = s.turns?.find((x) => x.turn_number === turnNumber);
    return s.status === 'completed' || s.status === 'abandoned' || Boolean(t && (t.feedback != null || t.score != null)) || (s.turns?.length ?? 0) > (after.turns?.length ?? 0);
  };
  const s = evaluated(after) ? after : await pollUntil(() => endpoints.interview(interviewId), evaluated);
  const turn = s.turns?.find((x) => x.turn_number === turnNumber);
  const next = s.status === 'in_progress' ? s.turns?.find((x) => x.turn_number > turnNumber && !x.answer) : undefined;
  return { feedback: turn ? turnResult(turn) : { score: 0, summary: s.summary ?? 'Answer recorded.', criterion_scores: {} }, nextQuestion: next ? turnToQuestion(s, next) : null };
}

export function assessmentToQuestion(a: Assessment): PracticalQuestion {
  const d = a.difficulty === 'foundational' || a.difficulty === 'advanced' ? a.difficulty : 'intermediate';
  return { question_id: a.assessment_id, skill_id: a.skill_id, prompt: a.prompt ?? '', sequence: 1, difficulty: d, evidence: [], submission_format: 'code', evaluation_method: 'ai_static_review' };
}

export function assessmentResult(a: Assessment): VerificationResult | null {
  if (!a.result) return null;
  return { score: a.result.score ?? 0, summary: a.result.feedback ?? '', criterion_scores: (a.result.rubric_scores ?? {}) as Record<string, number> };
}

export async function submitAssessmentAnswer(assessmentId: string, answer: string): Promise<VerificationResult> {
  const after = await endpoints.submitAssessment(assessmentId, { answer_text: answer, code_snippet: answer });
  const graded = (a: Assessment) => Boolean(a.result) || a.status === 'graded';
  const a = graded(after) ? after : await pollUntil(() => endpoints.assessment(assessmentId), graded);
  return assessmentResult(a) ?? { score: 0, summary: 'Graded without feedback.', criterion_scores: {} };
}
