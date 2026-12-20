# SkillVault release candidate handoff

This branch combines the latest pushed AI repository intelligence, backend infrastructure, and verification source trees. It is a review candidate, **not a production deployment**.

## Source versions

- Backend infrastructure: `a531fa61a4ced2cfe4e95d98e9ce83fb7892bdf6`
- AI Strands follow-up: `19ab809abfe162ca06edc6ae33796df021469c67`
- Skill verification: `7967b81426fabeb210cbf8604e2d3fc02c87bfa4`
- Frontend portfolio: `2ebf0610b6d78d2f8031bf886c0c0197cf3996ac` (only repository scaffold; no frontend app or package manifest at this revision).

The canonical ASGI entry point is `uvicorn --factory backend.app:get_default_app --host 0.0.0.0 --port 8000`. Start the separate worker with `python -m backend.jobs.run_worker`. Do not expose the legacy in-memory intelligence router. The new repository-analysis worker requires a genuine Bedrock Mantle token, and its evidence scores remain provisional. Keep `BEDROCK_API_MODE=mantle` and `BEDROCK_MODEL_ID=openai.gpt-oss-120b` for the user's previously tested model.

## Required before release

- Push the actual frontend, including package manifest, lockfile, app routes and build configuration. Connect its auth and API client to canonical endpoints, including the verification components.
- Integrate the verification private-session service into canonical assessment/interview endpoints and worker registrations. Existing route scaffolds alone do not perform the real assessment service workflow. Complete owner-bound snapshot and immutable submission loading, public projections and persistence tests; do not claim completed verification based on repository evidence alone.
- Provision or confirm existing AWS DynamoDB, SQS, Cognito, S3, and least-privilege IAM runtime configuration. `infra/template.yaml` defines supporting infrastructure but does not provision an HTTP compute service or worker runtime. Review cost and permissions before provisioning.
- Deploy the API and a persistent worker, configure secrets in the hosting platform, then configure frontend API base URL and an exact CORS origin. Use production Cognito auth, not dev JWTs. Never put credentials into frontend variables or source control.
- Verify `/health`, `/ready`, sign-in, authorized repository import, worker completion with live GitHub/Bedrock/Strands evidence, assessment/interview completion, and public share links from the hosted UI. No hosted end-to-end test has been performed on this branch.

## Tests

Run `python -m pip install -r requirements-dev.txt`, `ruff check backend scripts tests`, `python -m pytest tests -q`, and `python scripts/export_openapi.py`. The ordinary tests are isolated from real AWS. To opt in to genuine inference, set a valid Bedrock credential in your shell without printing it and run `SKILLVAULT_LIVE_BEDROCK=1 BEDROCK_API_MODE=mantle BEDROCK_MODEL_ID=openai.gpt-oss-120b python -m pytest tests/test_live_bedrock.py -q`. For remote end-to-end analysis, run `python -m scripts.verify_live_ai https://github.com/skillvault-labs/skillvault` with the configured Bedrock token. Live requests may incur charges. Previous local snapshot inference success does not establish a live GitHub import or hosted application success.

Release-candidate local verification: 116 passed, 1 opt-in live test skipped; Ruff passed; OpenAPI export matched the committed contract. This is not a live infrastructure certification.
