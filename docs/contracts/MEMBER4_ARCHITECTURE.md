# SkillVault Backend Infrastructure Architecture (Member 4)

## Components Delivered

| Area | Modules | Purpose |
|---|---|---|
| Shared Contracts | `backend/schemas/*`, `docs/contracts/*`, `scripts/export_openapi.py` | Single source of truth for Pydantic v2 models and OpenAPI 3.1 contract |
| Configuration & Errors | `backend/core/config.py`, `backend/core/exceptions.py` | Validated `pydantic-settings` with prod guardrails + uniform `ErrorResponse` handlers |
| Observability | `backend/core/logging.py`, `backend/core/observability.py` | Structured JSON logs, secret redaction, `X-Request-ID`/trace propagation, CloudWatch EMF metrics |
| Authentication & RBAC | `backend/auth/cognito.py`, `backend/auth/rbac.py`, `backend/auth/share_tokens.py` | Real RS256 Cognito JWKS verification (key rotation), RBAC dependencies, IDOR checks, hashed share tokens |
| Security Controls | `backend/security/headers.py`, `rate_limit.py`, `webhooks.py`, `validation.py` | HSTS/CSP/frame headers, sliding-window rate limiter, HMAC-SHA256 webhooks, SSRF-safe URL validation |
| DynamoDB Layer | `backend/db/keys.py`, `backend/db/dynamodb.py`, `backend/db/repositories.py` | Single-table design, GSI1/GSI2, Decimal conversion, optimistic locking, cursor pagination, TTL, idempotency locks |
| Async Jobs | `backend/jobs/state_machine.py`, `queue.py`, `service.py`, `worker.py`, `run_worker.py` | Strict state machine, SQS + DLQ, exponential backoff + jitter, bounded concurrency async worker |
| AWS Services | `backend/aws/s3.py`, `backend/aws/events.py`, `backend/aws/secrets.py` | Encrypted tenant-isolated S3 + presigned URLs, EventBridge/SNS publisher, cached Secrets Manager/SSM loader |
| API Routers & App | `backend/api/deps.py`, `routes_*.py`, `backend/app.py` | Full FastAPI app factory mounting health, auth, repo, jobs, verification, portfolio, admin, and webhook routes |
| Deployment & IaC | `Dockerfile`, `docker-compose.yml`, `infra/template.yaml`, `.github/workflows/ci-cd.yml` | Multi-stage non-root container, local stack, AWS SAM/CloudFormation, OIDC-ready CI/CD |

## Security Guardrails

- Production startup **fails fast** if `DEBUG=true`, `AUTH_MODE!=cognito`, Cognito pool is missing, or wildcard CORS `*` is paired with `allow_credentials=True`.
- `backend/auth/cognito.py` validates `alg=RS256`, `kid`, signature, `iss`, `exp`, `token_use`, and `client_id` / `aud`.
- Share link tokens are prefixed opaque 256-bit secrets; only SHA-256 digests are persisted, verified in constant time.
- Public portfolio responses (`PublicPortfolioView`) strip emails, internal `user_id`s, audit logs, and raw errors. Revoked/expired tokens return uniform `404` responses.
- Repository URLs are strictly validated against `https://github.com/<owner>/<repo>` (blocks SSRF, private IPs, embedded credentials, non-standard ports, query/fragment injection).
- Structured logs automatically redact API keys, bearer tokens, AWS keys, passwords, and JWTs.

## Local Development

```bash
docker compose up --build
```

Services: API (`http://localhost:8000`), DynamoDB Local (`http://localhost:8001`), LocalStack (`http://localhost:4566`), and SQS Worker.

## Production Deployment (AWS SAM / CloudFormation)

```bash
sam validate --template infra/template.yaml
sam deploy --template infra/template.yaml \
  --stack-name skillvault-prod \
  --parameter-overrides Environment=production AllowedCorsOrigins=https://app.skillvault.dev \
  --capabilities CAPABILITY_NAMED_IAM
```
