"""Tests for shared Pydantic schemas, scoring rules, and OpenAPI contract export."""

import yaml

from backend.schemas import (
    AnalysisJobResponse,
    AnalysisReport,
    AnalysisStatusResponse,
    CompetencyRecord,
    EvidenceItem,
    ImportRepoRequest,
    ProficiencyLevel,
    ScoringWeights,
    compute_weighted_score,
    proficiency_for_score,
)
from scripts.export_openapi import export_openapi


def test_scoring_weights_sum_to_one():
    w = ScoringWeights()
    total = (
        w.repository_evidence
        + w.practical_assessments
        + w.project_defence_interview
        + w.individual_contributions
        + w.engineering_quality
    )
    assert round(total, 6) == 1.0


def test_weighted_score_and_proficiency_bands():
    assert compute_weighted_score(
        repository_evidence=100,
        practical_assessments=100,
        project_defence_interview=100,
        individual_contributions=100,
        engineering_quality=100,
    ) == 100.0
    assert compute_weighted_score(
        repository_evidence=80,
        practical_assessments=90,
        project_defence_interview=70,
        individual_contributions=60,
        engineering_quality=50,
    ) == 75.5
    assert proficiency_for_score(49.9) == ProficiencyLevel.FOUNDATIONAL
    assert proficiency_for_score(50.0) == ProficiencyLevel.INTERMEDIATE
    assert proficiency_for_score(70.0) == ProficiencyLevel.PROFICIENT
    assert proficiency_for_score(85.0) == ProficiencyLevel.ADVANCED


def test_member2_schema_compatibility():
    req = ImportRepoRequest(repository_url="https://github.com/skillvault-labs/skillvault")
    assert req.repository_url.startswith("https://github.com/")

    ev = EvidenceItem(
        file_path="backend/app.py",
        start_line=1,
        end_line=20,
        description="FastAPI factory setup",
        attribution_status="known",
    )
    comp = CompetencyRecord(
        skill_id="fastapi",
        skill_name="FastAPI",
        category="Backend",
        evidence=[ev],
    )
    report = AnalysisReport(
        repository_id="repo-1",
        commit_sha="abc123",
        competencies=[comp],
        overall_score=82.5,
        overall_proficiency="Proficient",
    )
    assert len(report.competencies) == 1

    job_resp = AnalysisJobResponse(job_id="j1", repository_id="r1", job_status="queued")
    assert job_resp.idempotent_replay is False

    status_resp = AnalysisStatusResponse(
        job_id="j1",
        status="succeeded",
        repository_id="r1",
        completed_competencies=1,
        overall_score=82.5,
    )
    assert status_resp.overall_score == 82.5


def test_openapi_export_contains_core_paths(tmp_path):
    yaml_path, json_path = export_openapi(output_dir=tmp_path)
    assert yaml_path.exists()
    assert json_path.exists()

    spec = yaml.safe_load(yaml_path.read_text(encoding="utf-8"))
    assert spec["openapi"].startswith("3.")
    paths = spec["paths"]
    for required in (
        "/health",
        "/ready",
        "/api/v1/auth/me",
        "/api/v1/repositories/import",
        "/api/v1/jobs/{job_id}",
        "/api/v1/analysis/{job_id}",
        "/api/v1/assessments",
        "/api/v1/interviews",
        "/api/v1/portfolio",
        "/api/v1/portfolio/share",
        "/api/v1/public/portfolios/{share_token}",
        "/api/v1/admin/audit-logs",
        "/api/v1/webhooks/github",
    ):
        assert required in paths, f"Missing contract path: {required}"
