/**
 * Centralized typed API client for the canonical SkillVault FastAPI backend.
 * Uses VITE_API_BASE_URL strictly. No direct AI provider calls.
 */

import { getAppConfig } from './config';
import type {
  AnalysisJobResponse,
  AnalysisStartRequest,
  AnalysisStatusResponse,
  AssessmentCreateRequest,
  AssessmentRecord,
  AssessmentSubmissionRequest,
  AuthMeResponse,
  CompetencyRecord,
  ErrorResponse,
  HealthResponse,
  ImportRepoRequest,
  InterviewResponseRequest,
  InterviewSession,
  InterviewStartRequest,
  JobRecord,
  PaginatedResponse,
  PortfolioExportResponse,
  PublicPortfolioView,
  PublishRequest,
  PublishResponse,
  ReadinessResponse,
  RepositoryRecord,
  ShareLinkCreateRequest,
  ShareLinkPublicMetadata,
  ShareLinkResponse,
  SkillPortfolio,
  UserProfile,
  UserUpdateRequest,
} from '../types/api';

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | null;
  readonly details: Record<string, unknown> | null;

  constructor(
    status: number,
    code: string,
    message: string,
    requestId: string | null = null,
    details: Record<string, unknown> | null = null,
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
  }

  get isUnauthorized(): boolean {
    return this.status === 401;
  }

  get isNetworkUnavailable(): boolean {
    return this.status === 0 || this.code === 'NETWORK_ERROR' || this.code === 'TIMEOUT';
  }
}

export interface ApiClientOptions {
  getAccessToken: () => Promise<string | null>;
  onUnauthorized?: () => void;
}

const SAFE_RETRY_METHODS = new Set(['GET', 'HEAD']);
const RETRYABLE_STATUSES = new Set([429, 502, 503, 504]);
const TERMINAL_JOB_STATUSES = new Set(['succeeded', 'failed', 'cancelled']);

export class SkillVaultApiClient {
  private readonly baseUrl: string;
  private readonly timeoutMs: number;
  private readonly getAccessToken: () => Promise<string | null>;
  private readonly onUnauthorized?: () => void;
  private readonly inFlightMutations = new Map<string, Promise<unknown>>();

  constructor(options: ApiClientOptions) {
    const cfg = getAppConfig();
    this.baseUrl = cfg.apiBaseUrl;
    this.timeoutMs = cfg.apiTimeoutMs;
    this.getAccessToken = options.getAccessToken;
    this.onUnauthorized = options.onUnauthorized;
  }

  private async request<T>(
    path: string,
    init: RequestInit = {},
    config: { auth?: boolean; retries?: number; signal?: AbortSignal } = {},
  ): Promise<T> {
    const { auth = true, retries, signal } = config;
    const method = (init.method ?? 'GET').toUpperCase();
    const maxRetries = retries ?? (SAFE_RETRY_METHODS.has(method) ? 2 : 0);

    const headers = new Headers(init.headers);
    if (!headers.has('Accept')) headers.set('Accept', 'application/json');
    if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');

    if (auth) {
      const token = await this.getAccessToken();
      if (token) {
        headers.set('Authorization', `Bearer ${token}`);
      }
    }

    const url = `${this.baseUrl}${path}`;

    for (let attempt = 0; attempt <= maxRetries; attempt++) {
      const controller = new AbortController();
      const timeoutId = window.setTimeout(() => controller.abort(), this.timeoutMs);

      const onExternalAbort = () => controller.abort();
      if (signal) {
        if (signal.aborted) {
          window.clearTimeout(timeoutId);
          throw new DOMException('Request cancelled', 'AbortError');
        }
        signal.addEventListener('abort', onExternalAbort, { once: true });
      }

      try {
        const response = await fetch(url, {
          ...init,
          method,
          headers,
          signal: controller.signal,
        });

        if (response.ok) {
          if (response.status === 204) return undefined as T;
          return (await response.json()) as T;
        }

        if (RETRYABLE_STATUSES.has(response.status) && attempt < maxRetries) {
          const retryAfter = Number(response.headers.get('Retry-After'));
          const delayMs = Number.isFinite(retryAfter) && retryAfter > 0
            ? Math.min(retryAfter * 1000, 4000)
            : 300 * 2 ** attempt;
          await new Promise((resolve) => window.setTimeout(resolve, delayMs));
          continue;
        }

        let code = 'HTTP_ERROR';
        let message = `Request failed with status ${response.status}.`;
        let requestId = response.headers.get('X-Request-ID');
        let details: Record<string, unknown> | null = null;

        const payload = (await response.json().catch(() => null)) as Partial<ErrorResponse> | null;
        if (payload?.error) {
          code = payload.error.code || code;
          message = payload.error.message || message;
          requestId = payload.error.request_id || requestId;
          details = payload.error.details ?? null;
        }

        if (response.status === 401 && auth && this.onUnauthorized) {
          this.onUnauthorized();
        }

        throw new ApiError(response.status, code, message, requestId, details);
      } catch (err) {
        if (err instanceof ApiError) throw err;
        if (signal?.aborted) {
          throw new DOMException('Request cancelled', 'AbortError');
        }
        const isTimeout = err instanceof DOMException && err.name === 'AbortError';
        if (attempt < maxRetries && SAFE_RETRY_METHODS.has(method)) {
          await new Promise((resolve) => window.setTimeout(resolve, 300 * 2 ** attempt));
          continue;
        }
        if (isTimeout) {
          throw new ApiError(0, 'TIMEOUT', 'The backend request timed out. Please try again.');
        }
        throw new ApiError(
          0,
          'NETWORK_ERROR',
          'SkillVault backend is unavailable. Check VITE_API_BASE_URL and try again.',
        );
      } finally {
        window.clearTimeout(timeoutId);
        if (signal) signal.removeEventListener('abort', onExternalAbort);
      }
    }

    throw new ApiError(0, 'NETWORK_ERROR', 'Request failed after bounded retries.');
  }

  private deduplicate<T>(key: string, fn: () => Promise<T>): Promise<T> {
    const existing = this.inFlightMutations.get(key) as Promise<T> | undefined;
    if (existing) return existing;
    const promise = fn().finally(() => {
      this.inFlightMutations.delete(key);
    });
    this.inFlightMutations.set(key, promise);
    return promise;
  }

  // Health (public)
  getHealth(signal?: AbortSignal): Promise<HealthResponse> {
    return this.request<HealthResponse>('/health', {}, { auth: false, signal });
  }

  getReadiness(signal?: AbortSignal): Promise<ReadinessResponse> {
    return this.request<ReadinessResponse>('/ready', {}, { auth: false, retries: 0, signal });
  }

  // Auth & Profile
  getAuthMe(signal?: AbortSignal): Promise<AuthMeResponse> {
    return this.request<AuthMeResponse>('/api/v1/auth/me', {}, { signal });
  }

  getMyProfile(signal?: AbortSignal): Promise<UserProfile> {
    return this.request<UserProfile>('/api/v1/users/me', {}, { signal });
  }

  updateMyProfile(payload: UserUpdateRequest): Promise<UserProfile> {
    return this.request<UserProfile>('/api/v1/users/me', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  // Repositories
  importRepository(payload: ImportRepoRequest, idempotencyKey?: string): Promise<AnalysisJobResponse> {
    const key = idempotencyKey || payload.idempotency_key;
    const headers: Record<string, string> = {};
    if (key) headers['Idempotency-Key'] = key;
    return this.deduplicate(`import:${payload.repository_url}`, () =>
      this.request<AnalysisJobResponse>('/api/v1/repositories/import', {
        method: 'POST',
        headers,
        body: JSON.stringify({ ...payload, idempotency_key: key }),
      }),
    );
  }

  listRepositories(limit = 25, cursor?: string, signal?: AbortSignal): Promise<PaginatedResponse<RepositoryRecord>> {
    const params = new URLSearchParams({ limit: String(limit) });
    if (cursor) params.set('cursor', cursor);
    return this.request<PaginatedResponse<RepositoryRecord>>(`/api/v1/repositories?${params.toString()}`, {}, { signal });
  }

  getRepository(repositoryId: string, signal?: AbortSignal): Promise<RepositoryRecord> {
    return this.request<RepositoryRecord>(`/api/v1/repositories/${encodeURIComponent(repositoryId)}`, {}, { signal });
  }

  deleteRepository(repositoryId: string): Promise<void> {
    return this.request<void>(`/api/v1/repositories/${encodeURIComponent(repositoryId)}`, {
      method: 'DELETE',
    });
  }

  // Analysis & Jobs
  startAnalysis(payload: AnalysisStartRequest, idempotencyKey?: string): Promise<AnalysisJobResponse> {
    const key = idempotencyKey || payload.idempotency_key;
    const headers: Record<string, string> = {};
    if (key) headers['Idempotency-Key'] = key;
    return this.deduplicate(`analysis:${payload.repository_id}`, () =>
      this.request<AnalysisJobResponse>('/api/v1/analysis/start', {
        method: 'POST',
        headers,
        body: JSON.stringify({ ...payload, idempotency_key: key }),
      }),
    );
  }

  getAnalysisStatus(jobId: string, signal?: AbortSignal): Promise<AnalysisStatusResponse> {
    return this.request<AnalysisStatusResponse>(`/api/v1/analysis/${encodeURIComponent(jobId)}`, {}, { signal });
  }

  listJobs(limit = 25, cursor?: string, signal?: AbortSignal): Promise<PaginatedResponse<JobRecord>> {
    const params = new URLSearchParams({ limit: String(limit) });
    if (cursor) params.set('cursor', cursor);
    return this.request<PaginatedResponse<JobRecord>>(`/api/v1/jobs?${params.toString()}`, {}, { signal });
  }

  getJob(jobId: string, signal?: AbortSignal): Promise<JobRecord> {
    return this.request<JobRecord>(`/api/v1/jobs/${encodeURIComponent(jobId)}`, {}, { signal });
  }

  cancelJob(jobId: string): Promise<JobRecord> {
    return this.request<JobRecord>(`/api/v1/jobs/${encodeURIComponent(jobId)}/cancel`, { method: 'POST' });
  }

  retryJob(jobId: string): Promise<JobRecord> {
    return this.request<JobRecord>(`/api/v1/jobs/${encodeURIComponent(jobId)}/retry`, { method: 'POST' });
  }

  async pollJobUntilSettled(
    jobId: string,
    options: {
      intervalMs?: number;
      maxAttempts?: number;
      signal?: AbortSignal;
      onUpdate?: (job: JobRecord) => void;
    } = {},
  ): Promise<JobRecord> {
    const { intervalMs = 2500, maxAttempts = 60, signal, onUpdate } = options;
    for (let attempt = 0; attempt < maxAttempts; attempt++) {
      const job = await this.getJob(jobId, signal);
      onUpdate?.(job);
      if (TERMINAL_JOB_STATUSES.has(job.status)) {
        return job;
      }
      await new Promise<void>((resolve, reject) => {
        const timer = window.setTimeout(resolve, intervalMs);
        if (signal) {
          signal.addEventListener(
            'abort',
            () => {
              window.clearTimeout(timer);
              reject(new DOMException('Polling cancelled', 'AbortError'));
            },
            { once: true },
          );
        }
      });
    }
    throw new ApiError(0, 'POLL_TIMEOUT', 'Job polling limit reached. Check status again shortly.');
  }

  // Skills & Competencies
  listSkills(repositoryId?: string, limit = 100, cursor?: string, signal?: AbortSignal): Promise<PaginatedResponse<CompetencyRecord>> {
    const params = new URLSearchParams({ limit: String(limit) });
    if (repositoryId) params.set('repository_id', repositoryId);
    if (cursor) params.set('cursor', cursor);
    return this.request<PaginatedResponse<CompetencyRecord>>(`/api/v1/skills?${params.toString()}`, {}, { signal });
  }

  listCompetencies(repositoryId?: string, limit = 100, cursor?: string, signal?: AbortSignal): Promise<PaginatedResponse<CompetencyRecord>> {
    const params = new URLSearchParams({ limit: String(limit) });
    if (repositoryId) params.set('repository_id', repositoryId);
    if (cursor) params.set('cursor', cursor);
    return this.request<PaginatedResponse<CompetencyRecord>>(`/api/v1/competencies?${params.toString()}`, {}, { signal });
  }

  // Practical Assessments
  createAssessment(payload: AssessmentCreateRequest): Promise<AssessmentRecord> {
    return this.request<AssessmentRecord>('/api/v1/assessments', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  listAssessments(limit = 25, cursor?: string, signal?: AbortSignal): Promise<PaginatedResponse<AssessmentRecord>> {
    const params = new URLSearchParams({ limit: String(limit) });
    if (cursor) params.set('cursor', cursor);
    return this.request<PaginatedResponse<AssessmentRecord>>(`/api/v1/assessments?${params.toString()}`, {}, { signal });
  }

  getAssessment(assessmentId: string, signal?: AbortSignal): Promise<AssessmentRecord> {
    return this.request<AssessmentRecord>(`/api/v1/assessments/${encodeURIComponent(assessmentId)}`, {}, { signal });
  }

  submitAssessment(assessmentId: string, payload: AssessmentSubmissionRequest): Promise<AssessmentRecord> {
    return this.deduplicate(`assess-submit:${assessmentId}`, () =>
      this.request<AssessmentRecord>(`/api/v1/assessments/${encodeURIComponent(assessmentId)}/submit`, {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    );
  }

  // Adaptive Project Defence Interviews
  startInterview(payload: InterviewStartRequest): Promise<InterviewSession> {
    return this.request<InterviewSession>('/api/v1/interviews', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  listInterviews(limit = 25, cursor?: string, signal?: AbortSignal): Promise<PaginatedResponse<InterviewSession>> {
    const params = new URLSearchParams({ limit: String(limit) });
    if (cursor) params.set('cursor', cursor);
    return this.request<PaginatedResponse<InterviewSession>>(`/api/v1/interviews?${params.toString()}`, {}, { signal });
  }

  getInterview(interviewId: string, signal?: AbortSignal): Promise<InterviewSession> {
    return this.request<InterviewSession>(`/api/v1/interviews/${encodeURIComponent(interviewId)}`, {}, { signal });
  }

  respondToInterview(interviewId: string, payload: InterviewResponseRequest): Promise<InterviewSession> {
    return this.deduplicate(`interview-respond:${interviewId}`, () =>
      this.request<InterviewSession>(`/api/v1/interviews/${encodeURIComponent(interviewId)}/respond`, {
        method: 'POST',
        body: JSON.stringify(payload),
      }),
    );
  }

  // Portfolio & Sharing
  getPortfolio(signal?: AbortSignal): Promise<SkillPortfolio> {
    return this.request<SkillPortfolio>('/api/v1/portfolio', {}, { signal });
  }

  listShareLinks(signal?: AbortSignal): Promise<ShareLinkPublicMetadata[]> {
    return this.request<ShareLinkPublicMetadata[]>('/api/v1/portfolio/share', {}, { signal });
  }

  createShareLink(payload: ShareLinkCreateRequest): Promise<ShareLinkResponse> {
    return this.request<ShareLinkResponse>('/api/v1/portfolio/share', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  revokeShareLink(shareId: string): Promise<ShareLinkPublicMetadata> {
    return this.request<ShareLinkPublicMetadata>(`/api/v1/portfolio/share/${encodeURIComponent(shareId)}`, {
      method: 'DELETE',
    });
  }

  publishPortfolio(payload: PublishRequest): Promise<PublishResponse> {
    return this.request<PublishResponse>('/api/v1/portfolio/publish', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  unpublishPortfolio(): Promise<void> {
    return this.request<void>('/api/v1/portfolio/publish', { method: 'DELETE' });
  }

  exportPortfolio(): Promise<PortfolioExportResponse> {
    return this.request<PortfolioExportResponse>('/api/v1/portfolio/export', { method: 'POST' });
  }

  // Public Portfolios (no auth)
  getPublicPortfolio(shareToken: string, signal?: AbortSignal): Promise<PublicPortfolioView> {
    return this.request<PublicPortfolioView>(
      `/api/v1/public/portfolios/${encodeURIComponent(shareToken)}`,
      {},
      { auth: false, signal },
    );
  }

  getPublishedPortfolioByUsername(username: string, signal?: AbortSignal): Promise<PublicPortfolioView> {
    return this.request<PublicPortfolioView>(
      `/api/v1/portfolio/${encodeURIComponent(username)}`,
      {},
      { auth: false, signal },
    );
  }
}
