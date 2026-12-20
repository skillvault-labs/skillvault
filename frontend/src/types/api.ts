/**
 * TypeScript API contract types aligned with docs/contracts/openapi.json
 * and backend/schemas/*.py.
 */

export type Role = 'candidate' | 'recruiter' | 'admin';

export type JobType =
  | 'repository_analysis'
  | 'assessment_evaluation'
  | 'interview_evaluation'
  | 'portfolio_export';

export type JobStatus =
  | 'queued'
  | 'running'
  | 'retrying'
  | 'succeeded'
  | 'failed'
  | 'cancelled';

export type RepositoryStatus = 'pending' | 'analyzing' | 'analyzed' | 'failed';

export type AttributionStatus = 'known' | 'unknown' | 'provisional' | 'commit-verified';

export type VerificationStatus =
  | 'provisional'
  | 'insufficient_evidence'
  | 'evidence_validated'
  | 'assessment_verified'
  | 'interview_verified'
  | 'verified'
  | 'disputed';

export type ProficiencyLevel = 'Foundational' | 'Intermediate' | 'Proficient' | 'Advanced';

export type AssessmentStatus =
  | 'draft'
  | 'in_progress'
  | 'submitted'
  | 'evaluating'
  | 'graded'
  | 'expired';

export type InterviewStatus = 'created' | 'in_progress' | 'completed' | 'abandoned';

export type ShareScope = 'summary' | 'verified_skills' | 'full_public';

export interface ErrorDetail {
  code: string;
  message: string;
  details?: Record<string, unknown> | null;
  request_id?: string | null;
}

export interface ErrorResponse {
  error: ErrorDetail;
}

export interface PaginatedResponse<T> {
  items: T[];
  next_cursor: string | null;
  count: number;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
}

export interface DependencyCheck {
  name: string;
  status: string;
  latency_ms?: number | null;
  detail?: string | null;
}

export interface ReadinessResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  checks: DependencyCheck[];
}

export interface UserProfile {
  user_id: string;
  email: string | null;
  display_name: string;
  headline: string;
  github_username: string | null;
  roles: Role[];
  created_at: string;
  updated_at: string;
  version: number;
}

export interface UserUpdateRequest {
  display_name?: string;
  headline?: string;
  github_username?: string;
}

export interface AuthMeResponse {
  user: UserProfile;
  roles: Role[];
  permissions: string[];
}

export interface ImportRepoRequest {
  repository_url: string;
  idempotency_key?: string;
}

export interface RepositoryRecord {
  repository_id: string;
  owner_user_id: string;
  repository_url: string;
  github_owner: string;
  github_repo: string;
  default_branch: string;
  latest_commit_sha: string | null;
  status: RepositoryStatus;
  latest_job_id: string | null;
  overall_score: number;
  competency_count: number;
  created_at: string;
  updated_at: string;
  version: number;
}

export interface RepositorySummary {
  repository_id: string;
  repository_url: string;
  github_owner: string;
  github_repo: string;
  default_branch: string;
  latest_commit_sha: string | null;
  status: RepositoryStatus;
  overall_score: number;
  competency_count: number;
  updated_at: string;
}

export interface EvidenceItem {
  file_path: string;
  start_line: number;
  end_line: number;
  description: string;
  attribution_status: AttributionStatus | string;
  commit_sha?: string | null;
  repository_id?: string | null;
}

export interface CompetencyRecord {
  skill_id: string;
  skill_name: string;
  category: string;
  evidence: EvidenceItem[];
  verification_status: VerificationStatus | string;
  confidence: number;
  score: number;
  assessment_topics: string[];
  repository_id?: string | null;
  commit_sha?: string | null;
  updated_at: string;
}

export interface AnalysisJobResponse {
  job_id: string;
  repository_id: string;
  job_status: JobStatus | string;
  idempotent_replay: boolean;
}

export interface AnalysisStatusResponse {
  job_id: string;
  status: JobStatus | string;
  repository_id: string;
  completed_competencies: number;
  overall_score: number;
  error: string | null;
  updated_at: string | null;
}

export interface JobSnapshotMetadata {
  default_branch?: string;
  commit_sha?: string;
  eligible_files?: number;
  files_analyzed?: number;
}

export interface JobRecord {
  job_id: string;
  owner_user_id: string;
  job_type: JobType;
  status: JobStatus;
  repository_id: string | null;
  repository_url: string | null;
  payload: Record<string, unknown>;
  result: {
    repository_id?: string;
    commit_sha?: string;
    default_branch?: string;
    completed_competencies?: number;
    overall_score?: number;
    overall_proficiency?: string;
    snapshot?: JobSnapshotMetadata;
    report?: {
      repository_id?: string;
      commit_sha?: string;
      overall_score?: number;
      overall_proficiency?: string;
      competency_count?: number;
      competencies?: CompetencyRecord[];
    };
    [key: string]: unknown;
  } | null;
  error: string | null;
  error_code: string | null;
  attempt: number;
  max_attempts: number;
  completed_competencies: number;
  overall_score: number;
  idempotency_key: string | null;
  correlation_id: string | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
  updated_at: string;
  next_retry_at: string | null;
  version: number;
}

export interface AnalysisStartRequest {
  repository_id: string;
  idempotency_key?: string;
}

export interface CompetencyScoreBreakdown {
  repository_evidence: number;
  practical_assessments: number;
  project_defence_interview: number;
  individual_contributions: number;
  engineering_quality: number;
  overall_score: number;
  proficiency_level: ProficiencyLevel;
}

export interface SkillPortfolio {
  user_id: string;
  display_name: string;
  headline: string;
  github_username: string | null;
  overall_score: number;
  overall_proficiency: ProficiencyLevel;
  score_breakdown: CompetencyScoreBreakdown;
  repositories: RepositorySummary[];
  competencies: CompetencyRecord[];
  verified_competency_count: number;
  total_competency_count: number;
  updated_at: string;
}

export interface PublicPortfolioView {
  display_name: string;
  headline: string;
  github_username: string | null;
  scope: ShareScope;
  overall_score: number;
  overall_proficiency: ProficiencyLevel;
  score_breakdown: CompetencyScoreBreakdown;
  competencies: CompetencyRecord[];
  repositories: RepositorySummary[];
  generated_at: string;
}

export interface ShareLinkCreateRequest {
  label: string;
  scope: ShareScope;
  expires_in_days: number;
}

export interface ShareLinkPublicMetadata {
  share_id: string;
  label: string;
  scope: ShareScope;
  revoked: boolean;
  expires_at: string;
  created_at: string;
  access_count: number;
  last_accessed_at: string | null;
}

export interface ShareLinkResponse {
  share_id: string;
  token: string;
  share_url: string;
  label: string;
  scope: ShareScope;
  expires_at: string;
}

export interface PublishRequest {
  username: string;
  scope: ShareScope;
  consent: boolean;
}

export interface PublishResponse {
  username: string;
  scope: ShareScope;
  public_path: string;
  consented_at: string;
}

export interface PortfolioExportResponse {
  job_id: string;
  status: string;
  download_url: string | null;
  expires_in_seconds: number | null;
}

export interface AssessmentCreateRequest {
  skill_id: string;
  skill_name: string;
  repository_id?: string;
  difficulty: 'foundational' | 'intermediate' | 'proficient' | 'advanced';
}

export interface AssessmentSubmissionRequest {
  answer_text: string;
  code_snippet?: string;
  language?: string;
}

export interface AssessmentResult {
  score: number;
  passed: boolean;
  feedback: string;
  rubric_scores: Record<string, number>;
  evaluated_at: string;
}

export interface AssessmentRecord {
  assessment_id: string;
  owner_user_id: string;
  skill_id: string;
  skill_name: string;
  repository_id: string | null;
  difficulty: string;
  status: AssessmentStatus;
  prompt: string;
  submission_text: string | null;
  submission_code: string | null;
  language: string | null;
  result: AssessmentResult | null;
  created_at: string;
  submitted_at: string | null;
  updated_at: string;
  version: number;
}

export interface InterviewTurn {
  turn_number: number;
  question: string;
  answer: string | null;
  score: number | null;
  feedback: string | null;
  referenced_files: string[];
  created_at: string;
}

export interface InterviewStartRequest {
  repository_id: string;
  target_skills: string[];
}

export interface InterviewResponseRequest {
  answer: string;
}

export interface InterviewSession {
  interview_id: string;
  owner_user_id: string;
  repository_id: string;
  target_skills: string[];
  status: InterviewStatus;
  turns: InterviewTurn[];
  overall_score: number;
  summary: string | null;
  created_at: string;
  completed_at: string | null;
  updated_at: string;
  version: number;
}
