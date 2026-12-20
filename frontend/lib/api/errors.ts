/** Shared error shape for every API failure, matching backend `{ error: { code, message, request_id } }`. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string | null;
  readonly details: unknown;

  constructor(opts: { status: number; code: string; message: string; requestId?: string | null; details?: unknown }) {
    super(opts.message);
    this.name = 'ApiError';
    this.status = opts.status;
    this.code = opts.code;
    this.requestId = opts.requestId ?? null;
    this.details = opts.details;
  }

  get isAuth() { return this.status === 401; }
  get isForbidden() { return this.status === 403; }
  get isNotFound() { return this.status === 404; }
  get isNetwork() { return this.status === 0; }
}

export async function toApiError(res: Response): Promise<ApiError> {
  let body: unknown = null;
  try { body = await res.json(); } catch { /* non-JSON body */ }
  const err = (body as { error?: { code?: string; message?: string; request_id?: string; details?: unknown } } | null)?.error;
  const detail = (body as { detail?: unknown } | null)?.detail;
  return new ApiError({
    status: res.status,
    code: err?.code ?? (res.status === 401 ? 'AUTHENTICATION_REQUIRED' : res.status === 403 ? 'FORBIDDEN' : `HTTP_${res.status}`),
    message: err?.message ?? (typeof detail === 'string' ? detail : defaultMessage(res.status)),
    requestId: err?.request_id ?? res.headers.get('x-request-id'),
    details: err?.details ?? detail,
  });
}

function defaultMessage(status: number) {
  if (status === 401) return 'Your session has ended. Sign in again.';
  if (status === 403) return 'You do not have access to this.';
  if (status === 404) return 'Not found.';
  if (status === 409) return 'This changed since you loaded it. Reload and try again.';
  if (status === 429) return 'Too many requests. Wait a moment and try again.';
  if (status >= 500) return 'The server could not complete the request.';
  return 'The request could not be completed.';
}

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) return e.message;
  if (e instanceof Error) return e.message;
  return 'Something went wrong.';
}
