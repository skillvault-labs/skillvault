import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, SkillVaultApiClient } from './apiClient';

describe('SkillVaultApiClient', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('attaches Bearer token and parses JSON responses', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(JSON.stringify({ items: [], next_cursor: null, count: 0 }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    );

    const client = new SkillVaultApiClient({
      getAccessToken: async () => 'test-jwt-token',
    });
    const res = await client.listRepositories();
    expect(res.items).toEqual([]);
    const callHeaders = new Headers(fetchSpy.mock.calls[0][1]?.headers);
    expect(callHeaders.get('Authorization')).toBe('Bearer test-jwt-token');
  });

  it('invokes onUnauthorized on 401 and throws typed ApiError', async () => {
    const onUnauthorized = vi.fn();
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: { code: 'AUTHENTICATION_REQUIRED', message: 'Token expired', request_id: 'req-1' },
        }),
        { status: 401, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    const client = new SkillVaultApiClient({
      getAccessToken: async () => 'expired-jwt',
      onUnauthorized,
    });

    await expect(client.getPortfolio()).rejects.toMatchObject({
      name: 'ApiError',
      status: 401,
      code: 'AUTHENTICATION_REQUIRED',
      requestId: 'req-1',
    });
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });

  it('handles network unavailable cleanly', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'));
    const client = new SkillVaultApiClient({ getAccessToken: async () => 'tok' });

    await expect(client.getPortfolio()).rejects.toBeInstanceOf(ApiError);
  });

  it('polls jobs until terminal status', async () => {
    const makeJob = (status: string) => ({
      job_id: 'job-1',
      owner_user_id: 'u1',
      job_type: 'repository_analysis',
      status,
      repository_id: 'r1',
      repository_url: 'https://github.com/a/b',
      payload: {},
      result: null,
      error: null,
      error_code: null,
      attempt: 1,
      max_attempts: 3,
      completed_competencies: 2,
      overall_score: 72.5,
      idempotency_key: null,
      correlation_id: null,
      created_at: '2026-12-20T00:00:00Z',
      started_at: null,
      completed_at: null,
      updated_at: '2026-12-20T00:00:01Z',
      next_retry_at: null,
      version: 1,
    });

    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(new Response(JSON.stringify(makeJob('queued')), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify(makeJob('running')), { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify(makeJob('succeeded')), { status: 200 }));

    const seen: string[] = [];
    const client = new SkillVaultApiClient({ getAccessToken: async () => 'tok' });
    const finalJob = await client.pollJobUntilSettled('job-1', {
      intervalMs: 1,
      maxAttempts: 5,
      onUpdate: (j) => seen.push(j.status),
    });

    expect(finalJob.status).toBe('succeeded');
    expect(seen).toEqual(['queued', 'running', 'succeeded']);
  });
});
