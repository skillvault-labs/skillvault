"""Canonical DynamoDB single-table key builders for SkillVault.

Table: ``SkillVaultTable``
Primary Key: ``PK`` (String), ``SK`` (String)
GSI1: ``GSI1PK`` (String), ``GSI1SK`` (String)  -- owner/status/token lookups
GSI2: ``GSI2PK`` (String), ``GSI2SK`` (String)  -- global admin/type/chronological lookups
TTL Attribute: ``ttl`` (Number, epoch seconds)
"""


def user_pk(user_id: str) -> str:
    return f"USER#{user_id}"


USER_PROFILE_SK = "PROFILE"


def repo_pk(user_id: str) -> str:
    return f"USER#{user_id}"


def repo_sk(repository_id: str) -> str:
    return f"REPO#{repository_id}"


def repo_gsi1_pk(repository_id: str) -> str:
    return f"REPO#{repository_id}"


def job_pk(job_id: str) -> str:
    return f"JOB#{job_id}"


JOB_META_SK = "META"


def job_gsi1_pk(user_id: str) -> str:
    return f"USER_JOBS#{user_id}"


def job_gsi1_sk(created_at: str, job_id: str) -> str:
    return f"{created_at}#{job_id}"


def job_gsi2_pk(status: str) -> str:
    return f"JOB_STATUS#{status}"


def job_gsi2_sk(created_at: str, job_id: str) -> str:
    return f"{created_at}#{job_id}"


def idempotency_pk(scope: str, key: str) -> str:
    return f"IDEM#{scope}#{key}"


IDEMPOTENCY_SK = "LOCK"


def competency_pk(user_id: str) -> str:
    return f"USER#{user_id}"


def competency_sk(repository_id: str, skill_id: str) -> str:
    return f"COMP#{repository_id}#{skill_id}"


def assessment_pk(user_id: str) -> str:
    return f"USER#{user_id}"


def assessment_sk(assessment_id: str) -> str:
    return f"ASSESS#{assessment_id}"


def assessment_gsi1_pk(assessment_id: str) -> str:
    return f"ASSESS#{assessment_id}"


def interview_pk(user_id: str) -> str:
    return f"USER#{user_id}"


def interview_sk(interview_id: str) -> str:
    return f"INTERVIEW#{interview_id}"


def interview_gsi1_pk(interview_id: str) -> str:
    return f"INTERVIEW#{interview_id}"


def share_pk(user_id: str) -> str:
    return f"USER#{user_id}"


def share_sk(share_id: str) -> str:
    return f"SHARE#{share_id}"


def share_token_gsi1_pk(token_hash: str) -> str:
    return f"SHARE_TOKEN#{token_hash}"


def audit_pk(day_iso: str) -> str:
    return f"AUDIT#{day_iso}"


def audit_sk(created_at: str, audit_id: str) -> str:
    return f"{created_at}#{audit_id}"


AUDIT_GSI2_PK = "AUDIT_ALL"
