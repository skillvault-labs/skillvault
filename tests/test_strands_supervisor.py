"""Tests for the Strands Agent Supervisor."""

import pytest

from backend.agents.strands_supervisor import SupervisorAgent
from backend.agents.bedrock_client import AnalysisReport, CompetencyRecord, EvidenceItem


class DeterministicBedrock:
    """Unit-test-only provider boundary. Production continues using AWS Bedrock."""

    def __init__(self):
        self.calls = 0

    async def invoke_structured_async(self, prompt, response_model, system_prompt=None):
        import re

        self.calls += 1
        repo = re.search(r"^Repository: (.+)$", prompt, re.MULTILINE)
        commit = re.search(r"^Commit: (.+)$", prompt, re.MULTILINE)
        assert repo is not None and commit is not None
        path = "src/auth.py" if "src/auth.py:" in prompt else "main.py"
        return response_model(
            repository_id=repo.group(1),
            commit_sha=commit.group(1),
            competencies=[
                CompetencyRecord(
                    skill_id="python",
                    skill_name="Python",
                    category="Programming",
                    evidence=[EvidenceItem(
                        file_path=path,
                        start_line=1,
                        end_line=1,
                        description="Python source file",
                        attribution_status="unknown",
                    )],
                    confidence=0.8,
                )
            ],
        )


def test_supervisor_agent_init():
    agent = SupervisorAgent()
    assert agent.bedrock is not None


def test_supervisor_analyze_repository_basic():
    agent = SupervisorAgent(bedrock_client=DeterministicBedrock())

    file_contents = {"main.py": "print('hello world')\n" * 5}
    report = agent.analyze_repository("repo_1", "abc123", file_contents)

    assert report.repository_id == "repo_1"
    assert report.commit_sha == "abc123"
    assert isinstance(report.competencies, list)
    assert isinstance(report.overall_score, float)


def test_supervisor_analyze_repository_with_evidence():
    agent = SupervisorAgent(bedrock_client=DeterministicBedrock())

    file_contents = {"src/auth.py": "def hmac_validate():\n    return True\n"}
    report = agent.analyze_repository("repo_2", "sha456", file_contents)

    assert report.repository_id == "repo_2"
    assert report.commit_sha == "sha456"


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


def test_supervisor_analysis_versions():
    agent = SupervisorAgent(bedrock_client=DeterministicBedrock())

    file_contents = {"main.py": "print('hello')"}
    report1 = agent.analyze_repository("repo_3", "sha1", file_contents)
    assert agent.analysis_versions.get("repo_3") == "sha1"
