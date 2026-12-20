# SkillVault Shared API Contracts & Team Integration Guide

**Owner:** Shreyas Joshi (Member 4 — Backend Infrastructure)  
**Machine-Readable Spec:** [openapi.yaml](./openapi.yaml) | [openapi.json](./openapi.json)  
**Data Schemas:** [DATA_SCHEMAS.md](./DATA_SCHEMAS.md)

---

## Authentication

All `/api/v1/*` endpoints (except `/api/v1/public/*` and `/api/v1/webhooks/*`) require:

```http
Authorization: Bearer <Cognito RS256 Access or ID JWT>
```

- Roles come from the `cognito:groups` claim (`candidate`, `recruiter`, `admin`). Default role is `candidate`.
- Every response includes `X-Request-ID`, `X-Response-Time-Ms`, and security headers.
- Rate-limited endpoints return `X-RateLimit-Limit`, `X-RateLimit-Remaining`, and `429` with `Retry-After`.

---

## Integration Guide by Workstream

### Member 1 — Frontend & Portfolio (`feat/frontend-portfolio`)

- **Auth / Profile:** `GET /api/v1/auth/me`, `GET /api/v1/users/me`, `PATCH /api/v1/users/me`
- **Import GitHub Repo:** `POST /api/v1/repositories/import` (returns `202 Accepted` with `job_id`, `repository_id`, `job_status`). Send an optional `Idempotency-Key` header to safely retry requests.
- **Poll Analysis Status:** `GET /api/v1/analysis/{job_id}` or `GET /api/v1/jobs/{job_id}`
- **Repositories:** `GET /api/v1/repositories`, `GET /api/v1/repositories/{id}`, `DELETE /api/v1/repositories/{id}`
- **Portfolio:** `GET /api/v1/portfolio`
- **Shareable Links:** `POST /api/v1/portfolio/share` (returns raw `token` **once**), `GET /api/v1/portfolio/share`, `DELETE /api/v1/portfolio/share/{share_id}`
- **Public View (no auth):** `GET /api/v1/public/portfolios/{share_token}` (returns privacy-filtered `PublicPortfolioView`)
- **Export:** `POST /api/v1/portfolio/export`
- **Pagination:** All list endpoints return `{ items, next_cursor, count }`. Pass `?limit=25&cursor=<next_cursor>`.
- **Error handling:** Read `response.error.code`, `response.error.message`, and `response.error.request_id`.

### Member 2 — AI & Repository Intelligence (`feat/ai-intelligence`)

- Shared models in `backend/schemas/intelligence.py` (`EvidenceItem`, `CompetencyRecord`, `AnalysisReport`, `AnalysisJobResponse`, `AnalysisStatusResponse`) are **backward-compatible** with `backend/agents/bedrock_client.py` and `backend/api/intelligence_router.py`.
- **Swapping in-memory `JOBS_DB` for durable DynamoDB + SQS:**
  1. Register your async analysis coroutine on `AsyncJobWorker`:
     ```python
     worker.register_handler(JobType.REPOSITORY_ANALYSIS, run_repo_analysis)
     ```
  2. Persist extracted competencies via `container.competencies.upsert(owner_user_id, repository_id, competency)`.
  3. Return `{"completed_competencies": len(report.competencies), "overall_score": report.overall_score, "analysis_report": report.model_dump(mode="json")}` from your handler; `AsyncJobWorker` automatically manages DynamoDB optimistic locking, retries, backoff, DLQ escalation, and EventBridge events.
- **Merge safety:** `feat/backend-infrastructure` intentionally does not modify `backend/main.py`, `backend/api/intelligence_router.py`, `backend/repositories/*`, or `backend/security/__init__.py` so PR #1 merges cleanly without conflicts.

### Member 3 — Skill Verification & Assessments (`feat/skill-verification`)

- Contract-backed endpoints live in `backend/api/routes_verification.py`:
  - `GET /api/v1/competencies`
  - `POST /api/v1/assessments`, `GET /api/v1/assessments`, `GET /api/v1/assessments/{id}`, `POST /api/v1/assessments/{id}/submit`
  - `POST /api/v1/interviews`, `GET /api/v1/interviews`, `GET /api/v1/interviews/{id}`, `POST /api/v1/interviews/{id}/respond`
- Submitting an assessment or interview response automatically enqueues `JobType.ASSESSMENT_EVALUATION` / `JobType.INTERVIEW_EVALUATION` on SQS.
- Register grading handlers on `AsyncJobWorker`, save results via `AssessmentRepository` / `InterviewRepository`, and use `compute_weighted_score` / `proficiency_for_score` from `backend/schemas/verification.py`.

---

## Regenerating the OpenAPI Contract

Whenever schemas or routes change:

```bash
python scripts/export_openapi.py
```

CI fails if `docs/contracts/openapi.yaml` or `docs/contracts/openapi.json` drifts from the code.
