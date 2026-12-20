"""Regression tests for spec-aligned endpoints, publish consent, and stale-job recovery."""

from datetime import UTC, datetime, timedelta

from backend.schemas.common import JobStatus, JobType
from backend.schemas.intelligence import CompetencyRecord, EvidenceItem


def _h(token_factory, sub, groups=None):
    return {"Authorization": f"Bearer {token_factory(sub=sub, groups=groups or ['candidate'])}"}


def test_skills_endpoints_are_owner_scoped(client, container, token_factory):
    container.competencies.upsert(
        "alice", "r1",
        CompetencyRecord(
            skill_id="api-security", skill_name="API Security", category="Security",
            evidence=[EvidenceItem(file_path="src/auth.ts", start_line=10, end_line=25,
                                   description="HMAC request validation")],
        ),
    )
    a, b = _h(token_factory, "alice"), _h(token_factory, "bob")
    assert client.get("/api/v1/skills", headers=a).json()["count"] == 1
    ev = client.get("/api/v1/skills/api-security/evidence", headers=a)
    assert ev.status_code == 200 and ev.json()[0]["file_path"] == "src/auth.ts"
    # Bob cannot see Alice's skills/evidence
    assert client.get("/api/v1/skills", headers=b).json()["count"] == 0
    assert client.get("/api/v1/skills/api-security/evidence", headers=b).status_code == 404
    assert client.get("/api/v1/skills").status_code == 401


def test_analysis_start_idor_and_idempotency(client, token_factory):
    a, b = _h(token_factory, "alice"), _h(token_factory, "bob")
    imp = client.post("/api/v1/repositories/import",
                      json={"repository_url": "https://github.com/org/repo"}, headers=a).json()
    body = {"repository_id": imp["repository_id"], "idempotency_key": "restart-key-001"}
    assert client.post("/api/v1/analysis/start", json=body, headers=b).status_code == 403
    r1 = client.post("/api/v1/analysis/start", json=body, headers=a)
    r2 = client.post("/api/v1/analysis/start", json=body, headers=a)
    assert r1.status_code == 202
    assert r1.json()["job_id"] == r2.json()["job_id"] and r2.json()["idempotent_replay"] is True
    # Mass assignment rejected
    bad = client.post("/api/v1/analysis/start", json={**body, "owner_user_id": "bob"}, headers=a)
    assert bad.status_code == 422


def test_publish_requires_consent_and_enforces_privacy(client, token_factory):
    a, b = _h(token_factory, "alice"), _h(token_factory, "bob")
    client.patch("/api/v1/users/me", json={"display_name": "Alice"}, headers=a)

    # Not published -> 404; no consent -> 400
    assert client.get("/api/v1/portfolio/alice-dev").status_code == 404
    no_consent = client.post("/api/v1/portfolio/publish",
                             json={"username": "alice-dev", "consent": False}, headers=a)
    assert no_consent.status_code == 400
    # Reserved / malformed usernames rejected
    for bad in ("share", "ab", "Bad_Name!"):
        # 400 from handler validation, 422 from schema length validation; both reject.
        assert client.post("/api/v1/portfolio/publish",
                           json={"username": bad, "consent": True}, headers=a).status_code in (400, 422)

    ok = client.post("/api/v1/portfolio/publish",
                     json={"username": "alice-dev", "consent": True}, headers=a)
    assert ok.status_code == 200
    pub = client.get("/api/v1/portfolio/alice-dev")
    assert pub.status_code == 200
    assert "email" not in pub.json() and "user_id" not in pub.json()

    # Username takeover blocked
    assert client.post("/api/v1/portfolio/publish",
                       json={"username": "alice-dev", "consent": True}, headers=b).status_code == 409

    # Unpublish removes access
    assert client.delete("/api/v1/portfolio/publish", headers=a).status_code == 204
    assert client.get("/api/v1/portfolio/alice-dev").status_code == 404
    # Existing literal routes are not shadowed
    assert client.get("/api/v1/portfolio/share", headers=a).status_code == 200


def test_stale_running_job_is_recovered_and_redelivered(container):
    job, _ = container.job_service.enqueue_job(
        owner_user_id="u1", job_type=JobType.REPOSITORY_ANALYSIS, repository_id="r1", max_attempts=3
    )
    running = container.job_service.mark_running(job.job_id)
    # Fresh jobs are not touched
    assert container.job_service.recover_stale_jobs(stale_after_seconds=600) == []

    # Age the job to simulate a crashed worker
    old = (datetime.now(UTC) - timedelta(hours=1)).isoformat().replace("+00:00", "Z")
    from backend.db import keys
    container.db.table.update_item(
        Key={"PK": keys.job_pk(job.job_id), "SK": keys.JOB_META_SK},
        UpdateExpression="SET updated_at = :t",
        ExpressionAttributeValues={":t": old},
    )
    recovered = container.job_service.recover_stale_jobs(stale_after_seconds=600)
    assert [j.job_id for j in recovered] == [running.job_id]
    assert container.job_service.get_job(job.job_id).status == JobStatus.RETRYING
    assert container.job_service.get_job(job.job_id).error_code == "WORKER_INTERRUPTED"
