"""Typed single-table DynamoDB repositories with optimistic concurrency and owner scoping."""

import time
from typing import Any

from backend.core.exceptions import ConflictError, NotFoundError
from backend.db import keys
from backend.db.dynamodb import DynamoDBClient
from backend.schemas.audit import AuditLogEntry
from backend.schemas.auth import UserProfile
from backend.schemas.common import JobStatus, utc_now_iso
from backend.schemas.intelligence import CompetencyRecord, JobRecord
from backend.schemas.portfolio import ShareLinkRecord
from backend.schemas.repository import RepositoryRecord
from backend.schemas.verification import AssessmentRecord, InterviewSession

_META_KEYS = frozenset({"PK", "SK", "GSI1PK", "GSI1SK", "GSI2PK", "GSI2SK", "entity_type"})


def _strip_keys(item: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in item.items() if k not in _META_KEYS}


class UserRepository:
    def __init__(self, db: DynamoDBClient) -> None:
        self.db = db

    def get(self, user_id: str) -> UserProfile | None:
        item = self.db.get_item(keys.user_pk(user_id), keys.USER_PROFILE_SK)
        return UserProfile.model_validate(_strip_keys(item)) if item else None

    def upsert(self, profile: UserProfile) -> UserProfile:
        profile.updated_at = utc_now_iso()
        item = {
            "PK": keys.user_pk(profile.user_id),
            "SK": keys.USER_PROFILE_SK,
            "entity_type": "USER",
            **profile.model_dump(mode="json"),
        }
        self.db.put_item(item)
        return profile

    def save_with_version(self, profile: UserProfile, expected_version: int) -> UserProfile:
        profile.version = expected_version + 1
        profile.updated_at = utc_now_iso()
        item = {
            "PK": keys.user_pk(profile.user_id),
            "SK": keys.USER_PROFILE_SK,
            "entity_type": "USER",
            **profile.model_dump(mode="json"),
        }
        self.db.put_item(
            item,
            condition_expression="#v = :expected",
            expression_attribute_names={"#v": "version"},
            expression_attribute_values={":expected": expected_version},
        )
        return profile


class RepositoryRepository:
    def __init__(self, db: DynamoDBClient) -> None:
        self.db = db

    def create(self, repo: RepositoryRecord) -> RepositoryRecord:
        item = {
            "PK": keys.repo_pk(repo.owner_user_id),
            "SK": keys.repo_sk(repo.repository_id),
            "GSI1PK": keys.repo_gsi1_pk(repo.repository_id),
            "GSI1SK": keys.repo_pk(repo.owner_user_id),
            "entity_type": "REPOSITORY",
            **repo.model_dump(mode="json"),
        }
        self.db.put_item(
            item,
            condition_expression="attribute_not_exists(PK) AND attribute_not_exists(SK)",
        )
        return repo

    def save(self, repo: RepositoryRecord, *, expected_version: int | None = None) -> RepositoryRecord:
        repo.updated_at = utc_now_iso()
        if expected_version is not None:
            repo.version = expected_version + 1
        item = {
            "PK": keys.repo_pk(repo.owner_user_id),
            "SK": keys.repo_sk(repo.repository_id),
            "GSI1PK": keys.repo_gsi1_pk(repo.repository_id),
            "GSI1SK": keys.repo_pk(repo.owner_user_id),
            "entity_type": "REPOSITORY",
            **repo.model_dump(mode="json"),
        }
        if expected_version is not None:
            self.db.put_item(
                item,
                condition_expression="#v = :expected",
                expression_attribute_names={"#v": "version"},
                expression_attribute_values={":expected": expected_version},
            )
        else:
            self.db.put_item(item)
        return repo

    def get_by_id(self, repository_id: str) -> RepositoryRecord | None:
        items, _ = self.db.query_gsi1(keys.repo_gsi1_pk(repository_id), limit=1)
        if not items:
            return None
        return RepositoryRecord.model_validate(_strip_keys(items[0]))

    def list_by_user(
        self, owner_user_id: str, *, limit: int = 25, cursor: str | None = None
    ) -> tuple[list[RepositoryRecord], str | None]:
        items, next_cursor = self.db.query(
            pk_value=keys.repo_pk(owner_user_id),
            sk_prefix="REPO#",
            limit=limit,
            cursor=cursor,
        )
        return [RepositoryRecord.model_validate(_strip_keys(i)) for i in items], next_cursor

    def delete(self, owner_user_id: str, repository_id: str) -> None:
        self.db.delete_item(keys.repo_pk(owner_user_id), keys.repo_sk(repository_id))


class JobRepository:
    def __init__(self, db: DynamoDBClient, *, ttl_days: int = 30) -> None:
        self.db = db
        self.ttl_days = ttl_days

    def _job_item(self, job: JobRecord) -> dict[str, Any]:
        if job.ttl is None:
            job.ttl = int(time.time()) + (self.ttl_days * 86400)
        status_str = job.status.value if isinstance(job.status, JobStatus) else str(job.status)
        return {
            "PK": keys.job_pk(job.job_id),
            "SK": keys.JOB_META_SK,
            "GSI1PK": keys.job_gsi1_pk(job.owner_user_id),
            "GSI1SK": keys.job_gsi1_sk(job.created_at, job.job_id),
            "GSI2PK": keys.job_gsi2_pk(status_str),
            "GSI2SK": keys.job_gsi2_sk(job.created_at, job.job_id),
            "entity_type": "JOB",
            **job.model_dump(mode="json"),
        }

    def create(self, job: JobRecord) -> JobRecord:
        self.db.put_item(
            self._job_item(job),
            condition_expression="attribute_not_exists(PK)",
        )
        return job

    def get(self, job_id: str) -> JobRecord | None:
        item = self.db.get_item(keys.job_pk(job_id), keys.JOB_META_SK, consistent_read=True)
        return JobRecord.model_validate(_strip_keys(item)) if item else None

    def save(self, job: JobRecord, *, expected_version: int) -> JobRecord:
        job.version = expected_version + 1
        job.updated_at = utc_now_iso()
        self.db.put_item(
            self._job_item(job),
            condition_expression="#v = :expected",
            expression_attribute_names={"#v": "version"},
            expression_attribute_values={":expected": expected_version},
        )
        return job

    def list_by_user(
        self, owner_user_id: str, *, limit: int = 25, cursor: str | None = None
    ) -> tuple[list[JobRecord], str | None]:
        items, next_cursor = self.db.query_gsi1(
            keys.job_gsi1_pk(owner_user_id),
            limit=limit,
            cursor=cursor,
            scan_forward=False,
        )
        return [JobRecord.model_validate(_strip_keys(i)) for i in items], next_cursor

    def list_by_status(
        self, status: JobStatus, *, limit: int = 25, cursor: str | None = None
    ) -> tuple[list[JobRecord], str | None]:
        items, next_cursor = self.db.query_gsi2(
            keys.job_gsi2_pk(status.value),
            limit=limit,
            cursor=cursor,
            scan_forward=False,
        )
        return [JobRecord.model_validate(_strip_keys(i)) for i in items], next_cursor

    def reserve_idempotency_key(self, scope: str, idempotency_key: str, job_id: str) -> bool:
        """Atomically reserve an idempotency key. Returns False if already claimed."""
        ttl = int(time.time()) + 86400  # 24h dedup window
        try:
            self.db.put_item(
                {
                    "PK": keys.idempotency_pk(scope, idempotency_key),
                    "SK": keys.IDEMPOTENCY_SK,
                    "entity_type": "IDEMPOTENCY",
                    "job_id": job_id,
                    "created_at": utc_now_iso(),
                    "ttl": ttl,
                },
                condition_expression="attribute_not_exists(PK)",
            )
            return True
        except ConflictError:
            return False

    def lookup_idempotency_key(self, scope: str, idempotency_key: str) -> str | None:
        item = self.db.get_item(
            keys.idempotency_pk(scope, idempotency_key),
            keys.IDEMPOTENCY_SK,
            consistent_read=True,
        )
        return str(item["job_id"]) if item and "job_id" in item else None


class CompetencyRepository:
    def __init__(self, db: DynamoDBClient) -> None:
        self.db = db

    def upsert(self, owner_user_id: str, repository_id: str, competency: CompetencyRecord) -> CompetencyRecord:
        competency.repository_id = repository_id
        competency.updated_at = utc_now_iso()
        item = {
            "PK": keys.competency_pk(owner_user_id),
            "SK": keys.competency_sk(repository_id, competency.skill_id),
            "entity_type": "COMPETENCY",
            "owner_user_id": owner_user_id,
            **competency.model_dump(mode="json"),
        }
        self.db.put_item(item)
        return competency

    def list_by_user(
        self,
        owner_user_id: str,
        *,
        repository_id: str | None = None,
        limit: int = 100,
        cursor: str | None = None,
    ) -> tuple[list[CompetencyRecord], str | None]:
        prefix = f"COMP#{repository_id}#" if repository_id else "COMP#"
        items, next_cursor = self.db.query(
            pk_value=keys.competency_pk(owner_user_id),
            sk_prefix=prefix,
            limit=limit,
            cursor=cursor,
        )
        records = []
        for item in items:
            cleaned = _strip_keys(item)
            cleaned.pop("owner_user_id", None)
            records.append(CompetencyRecord.model_validate(cleaned))
        return records, next_cursor


class AssessmentRepository:
    def __init__(self, db: DynamoDBClient) -> None:
        self.db = db

    def create(self, assessment: AssessmentRecord) -> AssessmentRecord:
        item = {
            "PK": keys.assessment_pk(assessment.owner_user_id),
            "SK": keys.assessment_sk(assessment.assessment_id),
            "GSI1PK": keys.assessment_gsi1_pk(assessment.assessment_id),
            "GSI1SK": keys.assessment_pk(assessment.owner_user_id),
            "entity_type": "ASSESSMENT",
            **assessment.model_dump(mode="json"),
        }
        self.db.put_item(item, condition_expression="attribute_not_exists(PK) AND attribute_not_exists(SK)")
        return assessment

    def save(self, assessment: AssessmentRecord, *, expected_version: int) -> AssessmentRecord:
        assessment.version = expected_version + 1
        assessment.updated_at = utc_now_iso()
        item = {
            "PK": keys.assessment_pk(assessment.owner_user_id),
            "SK": keys.assessment_sk(assessment.assessment_id),
            "GSI1PK": keys.assessment_gsi1_pk(assessment.assessment_id),
            "GSI1SK": keys.assessment_pk(assessment.owner_user_id),
            "entity_type": "ASSESSMENT",
            **assessment.model_dump(mode="json"),
        }
        self.db.put_item(
            item,
            condition_expression="#v = :expected",
            expression_attribute_names={"#v": "version"},
            expression_attribute_values={":expected": expected_version},
        )
        return assessment

    def get_by_id(self, assessment_id: str) -> AssessmentRecord | None:
        items, _ = self.db.query_gsi1(keys.assessment_gsi1_pk(assessment_id), limit=1)
        return AssessmentRecord.model_validate(_strip_keys(items[0])) if items else None

    def list_by_user(
        self, owner_user_id: str, *, limit: int = 25, cursor: str | None = None
    ) -> tuple[list[AssessmentRecord], str | None]:
        items, next_cursor = self.db.query(
            pk_value=keys.assessment_pk(owner_user_id),
            sk_prefix="ASSESS#",
            limit=limit,
            cursor=cursor,
        )
        return [AssessmentRecord.model_validate(_strip_keys(i)) for i in items], next_cursor


class InterviewRepository:
    def __init__(self, db: DynamoDBClient) -> None:
        self.db = db

    def create(self, interview: InterviewSession) -> InterviewSession:
        item = {
            "PK": keys.interview_pk(interview.owner_user_id),
            "SK": keys.interview_sk(interview.interview_id),
            "GSI1PK": keys.interview_gsi1_pk(interview.interview_id),
            "GSI1SK": keys.interview_pk(interview.owner_user_id),
            "entity_type": "INTERVIEW",
            **interview.model_dump(mode="json"),
        }
        self.db.put_item(item, condition_expression="attribute_not_exists(PK) AND attribute_not_exists(SK)")
        return interview

    def save(self, interview: InterviewSession, *, expected_version: int) -> InterviewSession:
        interview.version = expected_version + 1
        interview.updated_at = utc_now_iso()
        item = {
            "PK": keys.interview_pk(interview.owner_user_id),
            "SK": keys.interview_sk(interview.interview_id),
            "GSI1PK": keys.interview_gsi1_pk(interview.interview_id),
            "GSI1SK": keys.interview_pk(interview.owner_user_id),
            "entity_type": "INTERVIEW",
            **interview.model_dump(mode="json"),
        }
        self.db.put_item(
            item,
            condition_expression="#v = :expected",
            expression_attribute_names={"#v": "version"},
            expression_attribute_values={":expected": expected_version},
        )
        return interview

    def get_by_id(self, interview_id: str) -> InterviewSession | None:
        items, _ = self.db.query_gsi1(keys.interview_gsi1_pk(interview_id), limit=1)
        return InterviewSession.model_validate(_strip_keys(items[0])) if items else None

    def list_by_user(
        self, owner_user_id: str, *, limit: int = 25, cursor: str | None = None
    ) -> tuple[list[InterviewSession], str | None]:
        items, next_cursor = self.db.query(
            pk_value=keys.interview_pk(owner_user_id),
            sk_prefix="INTERVIEW#",
            limit=limit,
            cursor=cursor,
        )
        return [InterviewSession.model_validate(_strip_keys(i)) for i in items], next_cursor


class ShareLinkRepository:
    def __init__(self, db: DynamoDBClient) -> None:
        self.db = db

    def create(self, share: ShareLinkRecord) -> ShareLinkRecord:
        item = {
            "PK": keys.share_pk(share.owner_user_id),
            "SK": keys.share_sk(share.share_id),
            "GSI1PK": keys.share_token_gsi1_pk(share.token_hash),
            "GSI1SK": keys.share_sk(share.share_id),
            "entity_type": "SHARE_LINK",
            **share.model_dump(mode="json"),
        }
        self.db.put_item(item, condition_expression="attribute_not_exists(PK) AND attribute_not_exists(SK)")
        return share

    def get_by_token_hash(self, token_hash: str) -> ShareLinkRecord | None:
        items, _ = self.db.query_gsi1(keys.share_token_gsi1_pk(token_hash), limit=1)
        return ShareLinkRecord.model_validate(_strip_keys(items[0])) if items else None

    def get(self, owner_user_id: str, share_id: str) -> ShareLinkRecord | None:
        item = self.db.get_item(keys.share_pk(owner_user_id), keys.share_sk(share_id))
        return ShareLinkRecord.model_validate(_strip_keys(item)) if item else None

    def list_by_user(
        self, owner_user_id: str, *, limit: int = 25, cursor: str | None = None
    ) -> tuple[list[ShareLinkRecord], str | None]:
        items, next_cursor = self.db.query(
            pk_value=keys.share_pk(owner_user_id),
            sk_prefix="SHARE#",
            limit=limit,
            cursor=cursor,
        )
        return [ShareLinkRecord.model_validate(_strip_keys(i)) for i in items], next_cursor

    def revoke(self, owner_user_id: str, share_id: str) -> ShareLinkRecord:
        existing = self.get(owner_user_id, share_id)
        if existing is None:
            raise NotFoundError("Share link not found")
        existing.revoked = True
        item = {
            "PK": keys.share_pk(existing.owner_user_id),
            "SK": keys.share_sk(existing.share_id),
            "GSI1PK": keys.share_token_gsi1_pk(existing.token_hash),
            "GSI1SK": keys.share_sk(existing.share_id),
            "entity_type": "SHARE_LINK",
            **existing.model_dump(mode="json"),
        }
        self.db.put_item(item)
        return existing

    def record_access(self, share: ShareLinkRecord) -> None:
        share.access_count += 1
        share.last_accessed_at = utc_now_iso()
        item = {
            "PK": keys.share_pk(share.owner_user_id),
            "SK": keys.share_sk(share.share_id),
            "GSI1PK": keys.share_token_gsi1_pk(share.token_hash),
            "GSI1SK": keys.share_sk(share.share_id),
            "entity_type": "SHARE_LINK",
            **share.model_dump(mode="json"),
        }
        self.db.put_item(item)


class PublishedPortfolioRepository:
    """Username -> published portfolio configuration (explicit consent record)."""

    def __init__(self, db: DynamoDBClient) -> None:
        self.db = db

    @staticmethod
    def _pk(username: str) -> str:
        return f"PORTFOLIO#{username}"

    def get(self, username: str) -> dict[str, Any] | None:
        item = self.db.get_item(self._pk(username), "CONFIG", consistent_read=True)
        return _strip_keys(item) if item else None

    def publish(self, username: str, owner_user_id: str, scope: str) -> dict[str, Any]:
        """Claim a username (unique) or update the caller's own existing claim."""
        existing = self.get(username)
        if existing and existing["owner_user_id"] != owner_user_id:
            raise ConflictError("Username is already taken")
        record = {
            "owner_user_id": owner_user_id,
            "username": username,
            "scope": scope,
            "consented_at": existing["consented_at"] if existing else utc_now_iso(),
            "updated_at": utc_now_iso(),
        }
        self.db.put_item({"PK": self._pk(username), "SK": "CONFIG", "entity_type": "PUBLISHED", **record})
        # Reverse pointer so one user can only hold one username.
        self.db.put_item(
            {"PK": keys.user_pk(owner_user_id), "SK": "PUBLISHED", "entity_type": "PUBLISHED_PTR", "username": username}
        )
        return record

    def username_for(self, owner_user_id: str) -> str | None:
        item = self.db.get_item(keys.user_pk(owner_user_id), "PUBLISHED")
        return item["username"] if item else None

    def unpublish(self, owner_user_id: str) -> bool:
        username = self.username_for(owner_user_id)
        if not username:
            return False
        self.db.delete_item(self._pk(username), "CONFIG")
        self.db.delete_item(keys.user_pk(owner_user_id), "PUBLISHED")
        return True


class AuditLogRepository:
    def __init__(self, db: DynamoDBClient, *, ttl_days: int = 365) -> None:
        self.db = db
        self.ttl_days = ttl_days

    def append(self, entry: AuditLogEntry) -> AuditLogEntry:
        if entry.ttl is None:
            entry.ttl = int(time.time()) + (self.ttl_days * 86400)
        day_iso = entry.created_at[:10]
        item = {
            "PK": keys.audit_pk(day_iso),
            "SK": keys.audit_sk(entry.created_at, entry.audit_id),
            "GSI2PK": keys.AUDIT_GSI2_PK,
            "GSI2SK": keys.audit_sk(entry.created_at, entry.audit_id),
            "entity_type": "AUDIT_LOG",
            **entry.model_dump(mode="json"),
        }
        self.db.put_item(item, condition_expression="attribute_not_exists(PK) AND attribute_not_exists(SK)")
        return entry

    def list_recent(
        self, *, limit: int = 50, cursor: str | None = None
    ) -> tuple[list[AuditLogEntry], str | None]:
        items, next_cursor = self.db.query_gsi2(
            keys.AUDIT_GSI2_PK,
            limit=limit,
            cursor=cursor,
            scan_forward=False,
        )
        return [AuditLogEntry.model_validate(_strip_keys(i)) for i in items], next_cursor
