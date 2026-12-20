# SkillVault Shared Data Schemas & DynamoDB Single-Table Design

**Owner:** Shreyas Joshi (Member 4 — Backend Infrastructure)  
**Branch:** `feat/backend-infrastructure`  
**Canonical Python Source:** `backend/schemas/`  
**Canonical OpenAPI Spec:** `docs/contracts/openapi.yaml`

---

## 1. DynamoDB Single-Table Design (`SkillVaultTable`)

- **Billing Mode:** `PAY_PER_REQUEST`
- **Primary Key:** `PK` (String), `SK` (String)
- **GSI1 (`GSI1PK`, `GSI1SK`):** Projection `ALL` — owner-scoped job timelines, direct ID lookups, share-token resolution
- **GSI2 (`GSI2PK`, `GSI2SK`):** Projection `ALL` — global job-status queues, admin audit log timelines
- **TTL Attribute:** `ttl` (Number, Unix epoch seconds)
- **Encryption:** AWS KMS CMK with automatic rotation + Point-in-Time Recovery (PITR)

### Key Schema & Access Patterns

| Entity | `PK` | `SK` | `GSI1PK` | `GSI1SK` | `GSI2PK` | `GSI2SK` | Notes |
|---|---|---|---|---|---|---|---|
| **UserProfile** | `USER#<user_id>` | `PROFILE` | — | — | — | — | Optimistic lock `version` |
| **RepositoryRecord** | `USER#<user_id>` | `REPO#<repo_id>` | `REPO#<repo_id>` | `USER#<user_id>` | — | — | Owner-scoped list + direct lookup |
| **JobRecord** | `JOB#<job_id>` | `META` | `USER_JOBS#<user_id>` | `<created_at>#<job_id>` | `JOB_STATUS#<status>` | `<created_at>#<job_id>` | Optimistic lock `version`, TTL 30d |
| **IdempotencyLock** | `IDEM#<scope>#<key>` | `LOCK` | — | — | — | — | Conditional write `attribute_not_exists(PK)`, TTL 24h |
| **CompetencyRecord** | `USER#<user_id>` | `COMP#<repo_id>#<skill_id>` | — | — | — | — | Query all or by repo prefix |
| **AssessmentRecord** | `USER#<user_id>` | `ASSESS#<assessment_id>` | `ASSESS#<assessment_id>` | `USER#<user_id>` | — | — | Optimistic lock `version` |
| **InterviewSession** | `USER#<user_id>` | `INTERVIEW#<interview_id>` | `INTERVIEW#<interview_id>` | `USER#<user_id>` | — | — | Optimistic lock `version` |
| **ShareLinkRecord** | `USER#<user_id>` | `SHARE#<share_id>` | `SHARE_TOKEN#<sha256>` | `SHARE#<share_id>` | — | — | Stores SHA-256 hash only; TTL = expiry |
| **AuditLogEntry** | `AUDIT#<YYYY-MM-DD>` | `<created_at>#<audit_id>` | — | — | `AUDIT_ALL` | `<created_at>#<audit_id>` | Append-only, TTL 365d |

---

## 2. Shared Enums

- **`Role`:** `candidate` | `recruiter` | `admin`
- **`JobType`:** `repository_analysis` | `assessment_evaluation` | `interview_evaluation` | `portfolio_export`
- **`JobStatus`:** `queued` | `running` | `retrying` | `succeeded` | `failed` | `cancelled`
- **`RepositoryStatus`:** `pending` | `analyzing` | `analyzed` | `failed`
- **`AttributionStatus`:** `known` | `unknown` | `provisional` | `commit-verified`
- **`VerificationStatus`:** `provisional` | `insufficient_evidence` | `evidence_validated` | `assessment_verified` | `interview_verified` | `verified` | `disputed`
- **`ProficiencyLevel`:** `Foundational` (<50) | `Intermediate` (50–69.99) | `Proficient` (70–84.99) | `Advanced` (85–100)
- **`AssessmentStatus`:** `draft` | `in_progress` | `submitted` | `evaluating` | `graded` | `expired`
- **`InterviewStatus`:** `created` | `in_progress` | `completed` | `abandoned`
- **`ShareScope`:** `summary` | `verified_skills` | `full_public`

---

## 3. Canonical Scoring Formula

Computed **server-side only** via `backend.schemas.verification.compute_weighted_score`:

| Component | Weight |
|---|---|
| Repository evidence | 25% |
| Practical assessments | 30% |
| Project defence interview | 25% |
| Individual contributions | 10% |
| Engineering quality | 10% |

All component scores and the final `overall_score` are clamped to `[0.0, 100.0]`.

---

## 4. Asynchronous Job State Machine

```
queued   -> running | failed | cancelled
running  -> succeeded | failed | retrying | cancelled
retrying -> running | failed | cancelled
failed   -> queued (manual retry only)
succeeded, cancelled -> (terminal)
```

Every transition is checked by `backend/jobs/state_machine.py` and persisted with optimistic concurrency (`#v = :expected`).

---

## 5. Error Envelope

Every 4xx/5xx response conforms to `ErrorResponse`:

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Repository 'abc' not found",
    "details": null,
    "request_id": "5b7b6e10-..."
  }
}
```
