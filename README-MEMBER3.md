# SkillVault — Member 3: Interview and Verification

Ankita · `feat/skill-verification`

## Implemented

- Repository-snapshot-grounded adaptive project defence interviews.
- Personalised practical static review tasks (no arbitrary code execution).
- Structured 0–4 rubric grading, deterministic 0–100 weighted arithmetic.
- Missingness-aware competency scoring (25/30/25/10/10 weights), coverage, level, status and audit metadata.
- Tenant-bound, commit-bound private sessions, one-time conditional writes, repeat-job recovery, shared DynamoDB adapter.
- Bounded model calls, strict validation, secret redaction, prompt-manipulation review flags; private rubrics never included in public state.
- Accessible verification-specific React components with code excerpts, previous responses and rubric feedback.
- Integration bridge for Member 2 evidence and Member 4 persistence/worker contracts.

## Local tests (Python 3.12+, Pydantic 2)

```bash
python -m pip install "pydantic>=2,<3"
PYTHONPATH=. python -m unittest discover -s tests -p test_verification.py -v
```

The suite tests isolated services and adapters with test-only fakes. It does not demonstrate live AWS access or browser functionality.

## Integration and limitations

See [verification integration](docs/verification-integration.md) for exact handoff to Shreya, Shreyas and Navya. Shared authentication, HTTP routing, queue/outbox, API schema and deployment belong to Member 4; this branch does not replace them. Shared API routes currently contain placeholder questions and require Member 4 to connect the provided generation/worker hooks before production use. Candidate-facing UI must be mounted by Member 1. Model judgements are not empirically calibrated and pattern-based injection detection is not proof of misconduct. No live Bedrock, DynamoDB, browser or deployment test was performed. Human review and correction must be supported in the integrated product.
