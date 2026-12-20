"""Opt-in paid AWS integration test; never uses canned model responses."""
import os

import pytest

from backend.agents.bedrock_client import BedrockClient
from backend.agents.strands_supervisor import SupervisorAgent


@pytest.mark.skipif(os.getenv("SKILLVAULT_LIVE_BEDROCK") != "1", reason="opt in to a real, potentially billable Bedrock request")
def test_live_bedrock_repository_analysis():
    model_id = os.getenv("BEDROCK_MODEL_ID")
    assert model_id, "Set BEDROCK_MODEL_ID to a model your AWS account can invoke"
    agent = SupervisorAgent(bedrock_client=BedrockClient(model_id=model_id))
    report = agent.analyze_repository("live-smoke-test", "test-commit", {
        "main.py": "def add(a: int, b: int) -> int:\n    return a + b\n",
    })
    assert report.repository_id == "live-smoke-test"
    assert report.commit_sha == "test-commit"
    assert any(c.evidence for c in report.competencies), "Live model returned no valid evidence"
    assert 0 < report.overall_score <= 100
