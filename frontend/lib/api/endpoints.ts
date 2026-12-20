import { api } from './client';
import type * as T from './types';

const v1 = '/api/v1';
const enc = encodeURIComponent;
const list = (limit = 50, cursor?: string | null) => ({ query: { limit, cursor } });

/** Every function maps 1:1 to an operation in docs/contracts/openapi.json. */
export const endpoints = {
  health: () => api.get<T.Health>('/health', { retries: 0, timeoutMs: 5000 }),

  // Auth / profile
  me: () => api.get<T.AuthMe>(`${v1}/auth/me`),
  profile: () => api.get<T.UserProfile>(`${v1}/users/me`),
  updateProfile: (body: T.UserUpdate) => api.patch<T.UserProfile>(`${v1}/users/me`, body),

  // Repositories & analysis
  repositories: (cursor?: string | null) => api.get<T.Page<T.Repository>>(`${v1}/repositories`, list(50, cursor)),
  repository: (id: string) => api.get<T.Repository>(`${v1}/repositories/${enc(id)}`),
  deleteRepository: (id: string) => api.del<void>(`${v1}/repositories/${enc(id)}`),
  importRepository: (repository_url: string, idempotencyKey: string) =>
    api.post<T.AnalysisJob>(`${v1}/repositories/import`, { repository_url, idempotency_key: idempotencyKey }, { headers: { 'Idempotency-Key': idempotencyKey } }),
  startAnalysis: (repository_id: string, idempotencyKey: string) =>
    api.post<T.AnalysisJob>(`${v1}/analysis/start`, { repository_id, idempotency_key: idempotencyKey }, { headers: { 'Idempotency-Key': idempotencyKey } }),
  analysisStatus: (jobId: string, signal?: AbortSignal) => api.get<T.AnalysisStatus>(`${v1}/analysis/${enc(jobId)}`, { signal, retries: 1 }),

  // Jobs
  jobs: () => api.get<T.Page<T.Job>>(`${v1}/jobs`, list(25)),
  job: (id: string) => api.get<T.Job>(`${v1}/jobs/${enc(id)}`),
  retryJob: (id: string) => api.post<T.Job>(`${v1}/jobs/${enc(id)}/retry`),
  cancelJob: (id: string) => api.post<T.Job>(`${v1}/jobs/${enc(id)}/cancel`),

  // Skills / competencies
  skills: () => api.get<T.Page<T.Competency>>(`${v1}/skills`, list(100)),
  skillEvidence: (skillId: string) => api.get<T.Evidence[]>(`${v1}/skills/${enc(skillId)}/evidence`),

  // Verification (Member 3 routes)
  assessments: () => api.get<T.Page<T.Assessment>>(`${v1}/assessments`, list(50)),
  assessment: (id: string, signal?: AbortSignal) => api.get<T.Assessment>(`${v1}/assessments/${enc(id)}`, { signal }),
  createAssessment: (body: T.AssessmentCreate) => api.post<T.Assessment>(`${v1}/assessments`, body),
  submitAssessment: (id: string, body: T.AssessmentSubmission) => api.post<T.Assessment>(`${v1}/assessments/${enc(id)}/submit`, body),
  interviews: () => api.get<T.Page<T.Interview>>(`${v1}/interviews`, list(50)),
  interview: (id: string, signal?: AbortSignal) => api.get<T.Interview>(`${v1}/interviews/${enc(id)}`, { signal }),
  startInterview: (body: T.InterviewStart) => api.post<T.Interview>(`${v1}/interviews`, body),
  respondInterview: (id: string, answer: string) => api.post<T.Interview>(`${v1}/interviews/${enc(id)}/respond`, { answer }),

  // Portfolio
  portfolio: () => api.get<T.Portfolio>(`${v1}/portfolio`),
  publish: (body: T.PublishRequest) => api.post<T.PublishResponse>(`${v1}/portfolio/publish`, body),
  unpublish: () => api.del<void>(`${v1}/portfolio/publish`),
  shareLinks: () => api.get<T.ShareLinkMeta[]>(`${v1}/portfolio/share`),
  createShareLink: (body: T.ShareLinkCreate) => api.post<T.ShareLink>(`${v1}/portfolio/share`, body),
  revokeShareLink: (id: string) => api.del<T.ShareLinkMeta>(`${v1}/portfolio/share/${enc(id)}`),

  // Admin
  adminMetrics: () => api.get<Record<string, unknown>>(`${v1}/admin/metrics`, { retries: 0 }),
  adminDlq: () => api.get<Record<string, unknown>>(`${v1}/admin/jobs/dlq`, { retries: 0 }),
};

/** Server-side, unauthenticated. `/portfolio/{username}` returns an untyped body (see integration gaps). */
export async function fetchPublishedPortfolio(username: string): Promise<T.PublicPortfolio | null> {
  try {
    return await api.get<T.PublicPortfolio>(`${v1}/portfolio/${enc(username)}`, { direct: true, retries: 1, timeoutMs: 8000 });
  } catch (e) {
    if ((e as { status?: number }).status === 404) return null;
    throw e;
  }
}

export const qk = {
  me: ['me'] as const,
  repositories: ['repositories'] as const,
  repository: (id: string) => ['repositories', id] as const,
  skills: ['skills'] as const,
  evidence: (id: string) => ['skills', id, 'evidence'] as const,
  jobs: ['jobs'] as const,
  analysis: (id: string) => ['analysis', id] as const,
  portfolio: ['portfolio'] as const,
  shareLinks: ['share-links'] as const,
  assessments: ['assessments'] as const,
  interviews: ['interviews'] as const,
  admin: ['admin'] as const,
};
