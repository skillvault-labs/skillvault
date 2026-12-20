"""End-to-end API integration test spanning auth, repos, jobs, verification, portfolio, sharing, export, and audit."""

from backend.schemas.intelligence import CompetencyRecord, EvidenceItem


def test_end_to_end_candidate_workflow(client, container, token_factory):
    headers = {
        "Authorization": f"Bearer {token_factory(sub='shreyas-4', email='shreyas@skillvault.dev', username='Shreyas')}"
    }
    admin_headers = {
        "Authorization": f"Bearer {token_factory(sub='admin-99', groups=['admin'])}"
    }

    # 1. Health & Readiness
    assert client.get("/health").status_code == 200
    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"

    # 2. Auth/me & profile update
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert "repository:import" in me.json()["permissions"]

    patch = client.patch(
        "/api/v1/users/me",
        json={"display_name": "Shreyas Joshi", "headline": "Cloud & Backend Engineer"},
        headers=headers,
    )
    assert patch.status_code == 200
    assert patch.json()["display_name"] == "Shreyas Joshi"

    # 3. Idempotent repository import
    imp1 = client.post(
        "/api/v1/repositories/import",
        json={"repository_url": "https://github.com/skillvault-labs/skillvault"},
        headers={**headers, "Idempotency-Key": "e2e-import-0001"},
    )
    imp2 = client.post(
        "/api/v1/repositories/import",
        json={"repository_url": "https://github.com/skillvault-labs/skillvault"},
        headers={**headers, "Idempotency-Key": "e2e-import-0001"},
    )
    assert imp1.status_code == 202 and imp2.status_code == 202
    assert imp1.json()["job_id"] == imp2.json()["job_id"]
    assert imp2.json()["idempotent_replay"] is True
    repo_id = imp1.json()["repository_id"]
    job_id = imp1.json()["job_id"]

    # 4. Seed verified competency & assessment + interview flow
    container.competencies.upsert(
        "shreyas-4",
        repo_id,
        CompetencyRecord(
            skill_id="aws-dynamodb",
            skill_name="Amazon DynamoDB",
            category="Cloud",
            verification_status="verified",
            score=90.0,
            evidence=[
                EvidenceItem(
                    file_path="backend/db/repositories.py",
                    start_line=1,
                    end_line=40,
                    description="Single-table design",
                    attribution_status="commit-verified",
                )
            ],
        ),
    )

    assess = client.post(
        "/api/v1/assessments",
        json={
            "skill_id": "aws-dynamodb",
            "skill_name": "Amazon DynamoDB",
            "repository_id": repo_id,
            "difficulty": "proficient",
        },
        headers=headers,
    )
    assert assess.status_code == 201
    aid = assess.json()["assessment_id"]
    submitted = client.post(
        f"/api/v1/assessments/{aid}/submit",
        json={"answer_text": "Use composite PK/SK with GSI1 for owner queries."},
        headers=headers,
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "submitted"

    interview = client.post(
        "/api/v1/interviews",
        json={"repository_id": repo_id, "target_skills": ["aws-dynamodb"]},
        headers=headers,
    )
    assert interview.status_code == 201
    iid = interview.json()["interview_id"]
    answered = client.post(
        f"/api/v1/interviews/{iid}/respond",
        json={"answer": "We used optimistic locking via version checks."},
        headers=headers,
    )
    assert answered.status_code == 200
    assert answered.json()["turns"][0]["answer"] is not None

    # 5. Portfolio retrieval
    portfolio = client.get("/api/v1/portfolio", headers=headers)
    assert portfolio.status_code == 200
    assert portfolio.json()["verified_competency_count"] == 1

    # 6. Create share link -> public redacted view -> revoke -> 404
    share = client.post(
        "/api/v1/portfolio/share",
        json={"label": "Recruiter Link", "scope": "verified_skills", "expires_in_days": 14},
        headers=headers,
    )
    assert share.status_code == 201
    token = share.json()["token"]
    share_id = share.json()["share_id"]

    public_view = client.get(f"/api/v1/public/portfolios/{token}")
    assert public_view.status_code == 200
    pub_json = public_view.json()
    assert pub_json["display_name"] == "Shreyas Joshi"
    assert "email" not in pub_json
    assert "user_id" not in pub_json
    assert len(pub_json["competencies"]) == 1

    revoked = client.delete(f"/api/v1/portfolio/share/{share_id}", headers=headers)
    assert revoked.status_code == 200 and revoked.json()["revoked"] is True
    assert client.get(f"/api/v1/public/portfolios/{token}").status_code == 404

    # 7. Export portfolio to S3 with presigned URL
    exported = client.post("/api/v1/portfolio/export", headers=headers)
    assert exported.status_code == 202
    assert exported.json()["download_url"] is not None

    # 8. Job cancellation
    cancelled = client.post(f"/api/v1/jobs/{job_id}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    # 9. Admin audit trail & metrics
    audit = client.get("/api/v1/admin/audit-logs", headers=admin_headers)
    assert audit.status_code == 200
    assert audit.json()["count"] >= 3

    metrics = client.get("/api/v1/admin/metrics", headers=admin_headers)
    assert metrics.status_code == 200
    assert metrics.json()["request_count"] > 0
