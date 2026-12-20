"""Tests for the Strands Agent Supervisor."""

import pytest
from botocore.exceptions import ClientError
from tests.conftest import converse_response

from backend.agents.strands_supervisor import SupervisorAgent
from backend.agents.bedrock_client import AnalysisReport, CompetencyRecord, EvidenceItem


def queue_report(runtime_stub, repo, commit, path, *, start=1, end=1):
    """Queue a model response at the AWS SDK boundary, not the supervisor boundary."""
    client, stub = runtime_stub
    report = AnalysisReport(
        repository_id=repo, commit_sha=commit,
        competencies=[CompetencyRecord(
            skill_id="python", skill_name="Python", category="Programming", confidence=0.8,
            evidence=[EvidenceItem(file_path=path, start_line=start, end_line=end,
                                   description="Python source file")],
        )],
    )
    stub.add_response("converse", converse_response("Python source implementation observations"))
    stub.add_response("converse", converse_response(report.model_dump_json()))
    return client


def test_supervisor_agent_init():
    agent = SupervisorAgent()
    assert agent.bedrock is not None


def test_supervisor_analyze_repository_basic(runtime_stub):
    agent = SupervisorAgent(bedrock_client=queue_report(runtime_stub, "repo_1", "abc123", "main.py"))

    file_contents = {"main.py": "print('hello world')\n" * 5}
    report = agent.analyze_repository("repo_1", "abc123", file_contents)

    assert report.repository_id == "repo_1"
    assert report.commit_sha == "abc123"
    assert isinstance(report.competencies, list)
    assert isinstance(report.overall_score, float)
    assert len(report.competencies) == 1
    assert report.overall_score == pytest.approx(66.0)
    assert report.competencies[0].evidence[0].file_path == "main.py"


def test_supervisor_analyze_repository_with_evidence(runtime_stub):
    agent = SupervisorAgent(bedrock_client=queue_report(runtime_stub, "repo_2", "sha456", "src/auth.py", end=2))

    file_contents = {"src/auth.py": "def hmac_validate():\n    return True\n"}
    report = agent.analyze_repository("repo_2", "sha456", file_contents)

    assert report.repository_id == "repo_2"
    assert report.commit_sha == "sha456"
    assert len(report.competencies[0].evidence) == 1
    assert report.competencies[0].evidence[0].end_line == 2


def test_supervisor_generate_questions():
    agent = SupervisorAgent()

    report = AnalysisReport(
        repository_id="repo_1",
        commit_sha="abc123",
        competencies=[
            CompetencyRecord(
                skill_id="api-security",
                skill_name="API Security",
                category="Security",
                evidence=[
                    EvidenceItem(
                        file_path="src/auth.py",
                        start_line=10,
                        end_line=25,
                        description="HMAC validation",
                        attribution_status="known",
                    )
                ],
                confidence=0.9,
            )
        ],
    )

    questions = agent.generate_repository_specific_questions(report)
    assert len(questions) > 0
    assert "API Security" in questions[0] or "api security" in questions[0].lower()


def test_supervisor_update_confidence():
    agent = SupervisorAgent()

    result = agent.update_competency_confidence("api-security", 0.85, "Manual review passed")
    assert result.skill_id == "api-security"
    assert result.confidence == 0.85


def test_supervisor_analysis_versions(runtime_stub):
    agent = SupervisorAgent(bedrock_client=queue_report(runtime_stub, "repo_3", "sha1", "main.py"))

    file_contents = {"main.py": "print('hello')"}
    report1 = agent.analyze_repository("repo_3", "sha1", file_contents)
    assert agent.analysis_versions.get("repo_3") == "sha1"
    queue_report(runtime_stub, "repo_3", "sha2", "main.py")
    report2 = agent.analyze_repository("repo_3", "sha2", file_contents)
    assert report1.commit_sha == "sha1"
    assert report2.commit_sha == "sha2"
    assert agent.analysis_versions.get("repo_3") == "sha2"


@pytest.mark.parametrize("path,end", [("missing.py", 1), ("main.py", 99)])
def test_supervisor_rejects_fabricated_evidence(runtime_stub, path, end):
    agent = SupervisorAgent(bedrock_client=queue_report(runtime_stub, "repo", "sha", path, end=end))
    report = agent.analyze_repository("repo", "sha", {"main.py": "print('hello')"})
    assert report.competencies[0].evidence == []
    assert report.competencies[0].verification_status == "insufficient_evidence"
    assert report.overall_score == 0.0


def test_supervisor_rejects_wrong_snapshot(runtime_stub):
    agent = SupervisorAgent(bedrock_client=queue_report(runtime_stub, "repo", "wrong-sha", "main.py"))
    with pytest.raises(ValueError, match="different repository or commit"):
        agent.analyze_repository("repo", "sha", {"main.py": "print('hello')"})
    assert "repo" not in agent.analysis_versions


def test_supervisor_failed_inference_does_not_record_success(runtime_stub):
    client, stub = runtime_stub
    agent = SupervisorAgent(bedrock_client=client)
    stub.add_client_error("converse", service_error_code="ValidationException", service_message="Operation not allowed")
    with pytest.raises(ClientError, match="Operation not allowed"):
        agent.analyze_repository("repo", "sha", {"main.py": "print('hello')"})
    assert "repo" not in agent.analysis_versions
