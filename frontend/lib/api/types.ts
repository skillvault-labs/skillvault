import type { components } from '@/types/api';

type S = components['schemas'];
export type UserProfile = S['UserProfile'];
export type AuthMe = S['AuthMeResponse'];
export type UserUpdate = S['UserUpdateRequest'];
export type Role = S['Role'];
export type Repository = S['RepositoryRecord'];
export type RepositorySummary = S['RepositorySummary'];
export type RepositoryStatus = S['RepositoryStatus'];
export type AnalysisJob = S['AnalysisJobResponse'];
export type AnalysisStatus = S['AnalysisStatusResponse'];
export type Job = S['JobRecord'];
export type JobStatus = S['JobStatus'];
export type Competency = S['CompetencyRecord'];
export type Evidence = S['EvidenceItem'];
export type VerificationStatus = S['VerificationStatus'];
export type AttributionStatus = S['AttributionStatus'];
export type Portfolio = S['SkillPortfolio'];
export type PublicPortfolio = S['PublicPortfolioView'];
export type ShareScope = S['ShareScope'];
export type PublishRequest = S['PublishRequest'];
export type PublishResponse = S['PublishResponse'];
export type ShareLinkCreate = S['ShareLinkCreateRequest'];
export type ShareLink = S['ShareLinkResponse'];
export type ShareLinkMeta = S['ShareLinkPublicMetadata'];
export type Assessment = S['AssessmentRecord'];
export type AssessmentCreate = S['AssessmentCreateRequest'];
export type AssessmentSubmission = S['AssessmentSubmissionRequest'];
export type Interview = S['InterviewSession'];
export type InterviewTurn = S['InterviewTurn'];
export type InterviewStart = S['InterviewStartRequest'];
export type ScoreBreakdown = S['CompetencyScoreBreakdown'];
export type Health = S['HealthResponse'];

export interface Page<T> { items: T[]; next_cursor?: string | null; count?: number }

export const TERMINAL_JOB_STATES: ReadonlySet<string> = new Set(['succeeded', 'failed', 'cancelled']);
export const VERIFIED_STATES: ReadonlySet<string> = new Set(['verified', 'assessment_verified', 'interview_verified', 'evidence_validated']);
export const isVerified = (c: Pick<Competency, 'verification_status'>) => VERIFIED_STATES.has(String(c.verification_status ?? 'provisional'));
