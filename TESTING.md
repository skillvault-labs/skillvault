# Testing and verification

## Reproduce

```bash
python -m pip install -r requirements-dev.txt
ruff check backend scripts tests
python -m pytest tests -q
python scripts/export_openapi.py
cd frontend
npm ci
npm run typecheck
npm run lint
npm run build
```

Unit and contract tests should run without real AWS credentials. Live inference is deliberately opt-in; a skipped live test is not a live pass.

```bash
# Populate AWS_BEARER_TOKEN_BEDROCK securely in the current shell beforehand.
SKILLVAULT_LIVE_BEDROCK=1 BEDROCK_API_MODE=mantle \
BEDROCK_MODEL_ID=openai.gpt-oss-120b python -m pytest tests/test_live_bedrock.py -q

# Remote GitHub → real AWS inference (may incur charges):
python -m scripts.verify_live_ai https://github.com/skillvault-labs/skillvault
```

## Evidence already reported

| Check | Result / scope |
|---|---|
| Earlier AI repair branch | 55 passed, including live Bedrock opt-in, user-provided console output |
| Actual local pinned repository snapshot | Strands / Bedrock analysis succeeded; 7 provisional competencies, pinned SHA `772226455c53e03582c178ad35f8a825c2d8e570` |
| Live GitHub fetch on developer's machine | Unsuccessful due to HTTPX/curl read/connect timeouts; not an end-to-end pass |
| Earlier integrated release review | 116 passed, 1 skipped; Ruff/OpenAPI reviewed, before final frontend deployment |
| Frontend | Type checking/lint/build reported successful; actual deployed homepage verified 20 Dec 2026 |
| Hosted complete workflow | Not yet verified; AWS resource configuration remains pending |

These are historical results and should not be advertised as a new test run on the latest combined branch. See [earlier release review](docs/release-readiness.md). Live external tests can be affected by credentials, network, quotas and service availability.

## Acceptance checklist

- [x] Live landing page loads.
- [x] Real Bedrock inference and Strands local snapshot analysis reported successful.
- [ ] Repeat full test suite on final integration revision.
- [ ] Verify hosted API health/readiness and Cognito sign-in.
- [ ] Complete remote GitHub ingestion and actual worker analysis.
- [ ] Verify interview/assessment responses, persisted results, and public sharing.
- [ ] Recheck authorization, stale evidence, prompt injection, secret redaction, restart recovery and error states.
