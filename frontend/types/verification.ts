/** Public verification DTOs. Hidden rubrics must NEVER be sent to browsers. */
export type EvidenceReference = {
  file_path: string;
  start_line: number;
  end_line: number;
  description: string;
  attribution_status: 'individual' | 'team' | 'unknown' | 'known' | 'provisional' | 'commit-verified';
  excerpt?: string | null;
};
export type VerificationQuestion = {
  question_id: string;
  skill_id: string;
  prompt: string;
  sequence: number;
  difficulty: "foundational" | "intermediate" | "advanced";
  evidence: EvidenceReference[];
};
export type PracticalQuestion = VerificationQuestion & {
  submission_format: 'text' | 'code';
  evaluation_method: 'ai_static_review';
};
export type VerificationResult = {
  score: number;
  summary: string;
  criterion_scores: Record<string, number>;
  criterion_feedback?: Record<string, string>;
  review_required?: boolean;
};
