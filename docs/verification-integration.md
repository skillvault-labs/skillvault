# Verification integration — Member 3 handoff

Inspected the current `feat/backend-infrastructure` API contracts and `feat/ai-intelligence` model interface. Do not duplicate public routes or redefine Member 4's persistence/API schemas. All code in this branch is under verification-specific directories, tests and documentation.

## Shreya — evidence

Use `backend.verification.integration.context_from_competency` with the actual owner-authorised pinned source snapshot, repository ID, analysis job ID, commit SHA and competency. It checks file existence, line ranges, commit/repository membership and extracts redacted bounded snippets. Never pass browser-supplied evidence or a fabricated source snapshot. Supports Member 4 attribution values (known, unknown, provisional, commit-verified) and existing individual/team values. Do not infer individual authorship from a repository-level assertion. Use the shared BedrockClient's `invoke_structured_async`; verification sends an explicit JSON schema and untrusted content separately from system instructions. Repository confidence remains provisional; no model-generated score directly verifies a person.

## Shreyas — API and private persistence

Current canonical paths per `docs/contracts/API_CONTRACTS.md` on your branch:

| Existing route | Member 3 integration |
| --- | --- |
| POST /api/v1/interviews | Resolve owned repo + completed analysis + target skill server-side, call service.start; return public question and persist private session mapping. |
| POST /api/v1/interviews/{id}/respond | Enforce owner, immutable current question ID/turn, and one pending submission; persist answer in owned record and enqueue INTERVIEW_EVALUATION. |
| POST /api/v1/assessments | Resolve owned skill from completed analysis (do not trust skill_name/difficulty claimed in request), call service.start_assessment, persist mapping and return public prompt. |
| POST /api/v1/assessments/{id}/submit | Claim one submission, enqueue ASSESSMENT_EVALUATION with immutable private session/question ID references. |
| GET existing interview/assessment endpoints | Return only public projections and feedback; never return private state. |
| GET /api/v1/competencies | After completed attempts, persist score_from_sessions result and project its status/score into shared competency schema. |

```python
from backend.agents.bedrock_client import BedrockClient
from backend.verification.integration import build_service
from backend.verification.jobs import VerificationJobHandlers

service = build_service(container, BedrockClient())
handlers = VerificationJobHandlers(service, load_submission, load_skill)
handlers.register(worker)
```

The two injected async loader callbacks are deliberately owned by Member 4:
- load_submission(job): resolve the authenticated user's immutable submission record; return private session ID, question ID and answer text. Use the queued turn number/question ID and conditional submission version; never use the latest mutable answer for an earlier queued job.
- load_skill(user_id, repository_id, analysis_id, commit_sha, skill_id): resolve owned trusted snapshot and validated evidence as above.
- Persist the private session ID in the protected integration mapping; if needed, extend the shared schema on Member 4's branch. Public question ID is separate from the public assessment/interview record ID.
- Worker returns only a public projection. Update the shared assessment/interview status/result or derive the HTTP response from this authoritative private state. On retry, handlers recover an already committed result by digest; conditional writes prevent double counting.

DynamoVerificationStore uses container.db and Member 4's ConflictError. It writes private items under VERIFY#<owner hash> / SESSION#<UUID> and performs strong-consistency reads and owner/version conditional updates. Do not include this partition in public portfolio or ordinary record listings. Use table encryption, least-privilege service credentials, retention/deletion policies, and authenticated owner checks. Keep candidate text out of logs; redaction is best-effort. Enforce rate/body limits, CSRF as applicable, queue idempotency/outbox, and safe error mapping (permission 404/403, conflict 409, invalid model/submission 422, provider failure 503). The existing shared route placeholders and missing response-turn guard require changes on Member 4's branch; no conflicting routes were introduced here.

## Navya — frontend

Mount InterviewWorkspace and PracticalAssessment from frontend/components/verification. Import public DTOs from frontend/types/verification. Supply authenticated callbacks that submit to canonical routes, await/poll completed evaluation, and map the safe projection (score, summary, criterion_scores, criterion_feedback, review_required, next question). Keep question_id separate from public record ID and reject stale results. Code snippets are plain text rendered as React children (no unsafe HTML). They are private to the candidate; don't publish them. Use shared app layouts, authentication client, and error/loading conventions. The frontend scaffold was not yet available during implementation, so these components have not been built or browser-tested.

## Score policy and review

Five initial weights are exactly 25/30/25/10/10. Missing values are excluded from the weighted-score denominator and reduce weighted coverage. At least the repository evidence, practical assessment and project defence must exist, coverage must reach 80%, and score must reach 70 to verify. Confidence is coverage when there is linked evidence, otherwise zero; this is a coverage proxy, not calibrated probability. Use score_from_sessions with owner-bound completed attempts from the same immutable analysis; partial, duplicate and review-flagged attempts cannot contribute to verification. Repository evidence, contribution and engineering dimensions must be trusted server-side inputs. Do not use the shared compute_weighted_score helper for missing evidence because it defaults missing values to zero. Preserve previous score records for reassessment/correction (new attempt or human-reviewed version, never overwrite history). Do not use score alone for hiring decisions. Redaction and injection detection are heuristic; review flagged submissions without accusing or automatically failing candidates. The AI provider can still make judgement errors. Complete adversarial and live AWS integration tests before production.

## Verification result

Run `PYTHONPATH=. python -m unittest discover -s tests -p test_verification.py -v`. Model and DynamoDB tests use explicit test fakes; no provider credentials or fabricated production results.
