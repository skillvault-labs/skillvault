"""Unit tests for Bedrock client and structured output models."""

import json

import pytest
from pydantic import BaseModel

from backend.agents.bedrock_client import BedrockClient, AnalysisReport, CompetencyRecord, EvidenceItem
from backend.security.ai_security import validate_evidence


class DummySchema(BaseModel):
    summary: str
    confidence: float


def test_bedrock_client_init():
    client = BedrockClient(region_name="us-east-1")
    assert client.region_name == "us-east-1"
    # Model ID may be fallback to sonnet-4.6 if the configured model is not invocable
    assert client.model_id in ("anthropic.claude-sonnet-5-5", "anthropic.claude-sonnet-4-6")


def _make_mock_response_payload():
    """Build a mock response dict shaped like a real Bedrock response."""
    response_body = {"content": [{"text": '{"summary": "test summary", "confidence": 0.9}'}]}
    return response_body


def test_bedrock_client_invoke_structured(monkeypatch):
    """Test that invoke_structured parses a valid model response into the schema."""
    client = BedrockClient()

    captured_body = {}

    class MockBody:
        def __init__(self, data):
            self._data = data

        def read(self):
            return self._data

    def capture_and_return(modelId=None, body=None, contentType=None, accept=None, **kwargs):
        captured_body["modelId"] = modelId
        captured_body["body"] = body
        captured_body["contentType"] = contentType
        captured_body["accept"] = accept
        response_body = _make_mock_response_payload()
        return {"body": MockBody(json.dumps(response_body).encode())}

    client.client.invoke_model = capture_and_return

    result = client.invoke_structured("test prompt", DummySchema)
    assert isinstance(result, DummySchema)
    assert result.summary == "test summary"
    assert result.confidence == 0.9


def test_bedrock_client_passes_system_prompt(monkeypatch):
    """Test that system_prompt is included in the model invocation body."""
    client = BedrockClient()
    captured = {}

    class MockBody:
        def __init__(self, data):
            self._data = data

        def read(self):
            return self._data

    def capture_and_return(modelId=None, body=None, contentType=None, accept=None, **kwargs):
        captured["body"] = json.loads(body)
        response_body = _make_mock_response_payload()
        return {"body": MockBody(json.dumps(response_body).encode())}

    client.client.invoke_model = capture_and_return

    client.invoke_structured("test prompt", DummySchema, system_prompt="You are helpful")
    assert captured["body"].get("system") == "You are helpful"


def test_analysis_report_structured_output():
    report = AnalysisReport(
        repository_id="repo_123",
        commit_sha="abc123456789",
        competencies=[
            CompetencyRecord(
                skill_id="python",
                skill_name="Python",
                category="Backend",
                confidence=0.95
            )
        ],
        overall_score=85.0
    )
    assert report.repository_id == "repo_123"
    assert report.commit_sha == "abc123456789"
    assert len(report.competencies) == 1
    assert report.competencies[0].skill_id == "python"
    assert report.overall_score == 85.0


def test_evidence_item_structured_output():
    evidence = EvidenceItem(
        file_path="src/main.py",
        start_line=10,
        end_line=25,
        description="HMAC request validation",
        attribution_status="known"
    )
    assert evidence.file_path == "src/main.py"
    assert evidence.start_line == 10
    assert evidence.end_line == 25
    assert evidence.description == "HMAC request validation"
    assert evidence.attribution_status == "known"


def test_invalid_evidence_validation():
    # start_line > end_line
    evidence_dict = {
        "file_path": "src/main.py",
        "start_line": 5,
        "end_line": 3,
        "description": "invalid ranges",
        "attribution_status": "unknown",
    }
    assert validate_evidence(evidence_dict, {}) is False

    # file does not exist
    evidence_dict = {
        "file_path": "nonexistent.py",
        "start_line": 1,
        "end_line": 10,
        "description": "invalid file",
        "attribution_status": "unknown",
    }
    assert validate_evidence(evidence_dict, {}) is False


def test_valid_evidence_validation():
    file_contents = {"src/main.py": "print('hello')\n" * 10}
    evidence_dict = {
        "file_path": "src/main.py",
        "start_line": 1,
        "end_line": 5,
        "description": "valid evidence",
        "attribution_status": "unknown",
    }
    assert validate_evidence(evidence_dict, file_contents) is True


def test_valid_evidence_within_file():
    file_contents = {"src/main.py": "line1\nline2\nline3\nline4\nline5\n"}
    evidence_dict = {
        "file_path": "src/main.py",
        "start_line": 2,
        "end_line": 4,
        "description": "lines 2-4",
        "attribution_status": "known",
    }
    assert validate_evidence(evidence_dict, file_contents) is True
