# API reference

The canonical ASGI factory is `backend.app:get_default_app`. Local base URL: `http://localhost:8000`. The [OpenAPI contract](contracts/openapi.json) defines schemas, authorization and response shapes. Use the canonical API, not the legacy in-memory intelligence router.

| Method / path | Purpose |
|---|---|
| GET /health, /ready | Liveness / dependency readiness |
| GET /api/v1/auth/me | Authenticated identity |
| GET, PATCH /api/v1/users/me | User record |
| GET /api/v1/repositories | List repositories |
| POST /api/v1/repositories/import | Import repository |
| GET, DELETE /api/v1/repositories/{repository_id} | Retrieve/delete owned repository |
| POST /api/v1/analysis/start | Queue analysis |
| GET /api/v1/analysis/{job_id} | Analysis progress |
| GET /api/v1/jobs, /api/v1/jobs/{job_id} | Jobs and status |
| POST /api/v1/jobs/{job_id}/retry, /cancel | Job lifecycle |
| GET /api/v1/skills, /competencies | Skills / competencies |
| GET /api/v1/skills/{skill_id}/evidence | Evidence |
| GET, POST /api/v1/interviews | Interviews (integration pending) |
| GET /api/v1/interviews/{interview_id} | Session detail |
| POST /api/v1/interviews/{interview_id}/respond | Submit interview response |
| GET, POST /api/v1/assessments | Assessments (integration pending) |
| GET /api/v1/assessments/{assessment_id} | Assessment detail |
| POST /api/v1/assessments/{assessment_id}/submit | Submit assessment |
| GET /api/v1/portfolio | Owner portfolio |
| POST /api/v1/portfolio/export | Export request |
| POST, DELETE /api/v1/portfolio/publish | Publish control |
| GET, POST /api/v1/portfolio/share | Share links |
| DELETE /api/v1/portfolio/share/{share_id} | Revoke share |
| GET /api/v1/public/portfolios/{share_token} | Token-based public projection |
| POST /api/v1/webhooks/github | GitHub webhook |
| GET /api/v1/admin/audit-logs, /jobs/dlq, /metrics | Administrative operations |

Endpoint existence is not proof of an integrated workflow. Hosted backend is currently unverified; verify authentication/ownership and review schema details before use. Frontend requests should use its same-origin BFF rather than exposing a developer token in a browser.
