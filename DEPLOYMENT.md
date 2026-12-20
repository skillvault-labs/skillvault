# Deployment

## Current preview

- Frontend: https://skillvault-web-hj0k.onrender.com — live, landing page confirmed.
- API: https://skillvault-api-hj0k.onrender.com — deployment not healthy; required AWS configuration remains outstanding.
- Integration source: `deploy/render-preview`.
- Render compute: free only; no paid worker was provisioned.

For production-like backend behavior, first provision/review AWS resources in [infra/render-preview.yaml](infra/render-preview.yaml), using an authorized AWS administrator and the documented change-set process. The full template [infra/template.yaml](infra/template.yaml) is a separate production-oriented design, not a pre-existing running stack.

**Follow [the actual Render runbook](docs/render-preview.md)** for exact environment and CloudFormation outputs. AWS inference and supporting services may cost money even when Render compute is free. Review credits, budgets and cleanup before execution.

## Local

Use `.env.example`, `frontend/.env.example`, and `docker-compose.yml` to configure documented local services, with an isolated development identity. Docker Desktop must be running for Compose. Local mock AWS resources are not AWS production resources. Dev authentication is strictly local, and genuine Bedrock calls still require authorized credentials.

## Validate after provisioning

1. Check deploy logs and `GET /health`, `GET /ready`.
2. Register/confirm/login with real Cognito and verify authorized access.
3. Import a small public repository, wait for the SQS worker and check commit-pinned evidence from actual Bedrock/Strands.
4. Confirm access controls, failure handling, retry/idempotency and job persistence across restart.
5. Separately validate assessments and public sharing; the current integration has known gaps.

Free Render sleep/restart can interrupt active work. Do not create artificial keep-alive traffic; verify recovery and disclose limitations. Suspend demonstration compute when no longer needed, revoke preview keys and review AWS retention/cost.
