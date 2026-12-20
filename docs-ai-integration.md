# AI workstream follow-up

The current AI module uses the real Strands SDK, with two distinct one-turn agents (repository architecture and competency evidence) and a text-only custom model adapter over the verified AWS Bedrock client. No agent tools, model-generated verification status, or inferred individual attribution are permitted. Deterministic evidence validation and scoring remain in the supervisor. The Mantle Responses API explicitly disables stored conversation state (`store: false`). This is not a four-agent workflow; contribution attribution still requires verified contributor metadata.

Install with `python -m pip install -r requirements-ai.txt`. Set `BEDROCK_API_MODE=mantle`, `BEDROCK_MODEL_ID=openai.gpt-oss-120b`, `AWS_REGION=us-east-1` and securely supply `AWS_BEARER_TOKEN_BEDROCK`. Do not commit the key. Run offline tests with `python -m pytest tests/ -q`. Run the potentially billable live test with `SKILLVAULT_LIVE_BEDROCK=1 python -m pytest tests/test_live_bedrock.py -v` in the correctly configured terminal. The previous live test passed before this follow-up; the new two-call workflow needs a new live verification.

## Shared worker handoff

`backend.agents.repository_analysis.analyze_github_repository(repository_id, repository_url)` returns `(AnalysisReport, RepositorySnapshot)`. Call from Member 4's canonical REPOSITORY_ANALYSIS handler only after resolving the owned repository record. The snapshot uses GitHub metadata's actual default branch, resolves an immutable commit/tree, fetches eligible nested regular source blobs by SHA, and verifies blob bytes. Public repositories only, maximum five eligible text files; the model sees a bounded prefix of complete redacted lines. Do not misrepresent this sampling as complete repository coverage. Do not store raw source in public job results; re-fetch evidence at the report's exact commit for Member 3's `context_from_competency`. Persist only the validated report and snapshot metadata using the canonical job service; reconcile repository state using Member 4's authenticated persistence. The standalone unauthenticated legacy router is intentionally not mounted in `backend.main`; use `backend.app:get_default_app` after integrating Member 4. Never deploy the legacy router publicly. The worker registration, authenticated API and frontend still need combined integration tests. No new AWS infrastructure was provisioned.

Run a real public GitHub ingestion plus the two Bedrock calls from the same configured terminal:

```bash
python -m scripts.verify_live_ai https://github.com/skillvault-labs/skillvault
```

This command verifies the pinned repository-to-model path, not the canonical authenticated API or deployed frontend. It prints only counts and the resolved commit, never the API key or source contents.
