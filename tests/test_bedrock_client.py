"""Unit tests for Bedrock client and structured output models."""

import pytest
from botocore.exceptions import ClientError
from pydantic import BaseModel, ValidationError

from backend.agents.bedrock_client import (
    AnalysisReport,
    BedrockClient,
    CompetencyRecord,
    EvidenceItem,
)
from backend.security.ai_security import validate_evidence
from tests.conftest import converse_response


class DummySchema(BaseModel):
    summary: str
    confidence: float


def test_bedrock_client_init(monkeypatch):
    monkeypatch.delenv("BEDROCK_MODEL_ID", raising=False)
    monkeypatch.setenv("BEDROCK_API_MODE", "converse")
    def reject_creation(*args, **kwargs):
        pytest.fail("Client construction must not resolve credentials or call AWS")
    monkeypatch.setattr("backend.agents.bedrock_client.boto3.client", reject_creation)
    client = BedrockClient(region_name="us-east-1")
    assert client.region_name == "us-east-1"
    assert client.model_id == "amazon.nova-micro-v1:0"


@pytest.mark.parametrize("model_id", [
    "global.amazon.nova-2-lite-v1:0",
    "us.meta.llama3-3-70b-instruct-v1:0",
    "us.anthropic.claude-sonnet-4-6",
])
def test_configured_model_preserved(monkeypatch, runtime_stub, model_id):
    original, stub = runtime_stub
    monkeypatch.setenv("BEDROCK_MODEL_ID", model_id)
    client = BedrockClient(runtime_client=original.client)
    assert client.model_id == model_id
    stub.add_response("converse", converse_response('{"summary":"test summary","confidence":0.9}'), {
        "modelId": model_id,
        "messages": [{"role": "user", "content": [{"text": "test prompt"}]}],
        "inferenceConfig": {"maxTokens": 4096, "temperature": 0.1},
    })
    assert client.invoke_structured("test prompt", DummySchema).summary == "test summary"


def test_bedrock_client_invoke_structured(runtime_stub):
    """Validate the real SDK request, response parsing and Pydantic schema offline."""
    client, stub = runtime_stub
    stub.add_response("converse", converse_response('{"summary":"test summary","confidence":0.9}'), {
        "modelId": client.model_id,
        "messages": [{"role": "user", "content": [{"text": "test prompt"}]}],
        "inferenceConfig": {"maxTokens": 4096, "temperature": 0.1},
    })
    result = client.invoke_structured("test prompt", DummySchema)
    assert isinstance(result, DummySchema)
    assert result.summary == "test summary"
    assert result.confidence == 0.9


def test_bedrock_client_passes_system_prompt(runtime_stub):
    client, stub = runtime_stub
    stub.add_response("converse", converse_response('{"summary":"test summary","confidence":0.9}'), {
        "modelId": client.model_id,
        "messages": [{"role": "user", "content": [{"text": "test prompt"}]}],
        "inferenceConfig": {"maxTokens": 4096, "temperature": 0.1},
        "system": [{"text": "You are helpful"}],
    })
    assert client.invoke_structured("test prompt", DummySchema, system_prompt="You are helpful").summary == "test summary"


def test_bedrock_rejection_is_not_hidden(runtime_stub):
    client, stub = runtime_stub
    stub.add_client_error("converse", service_error_code="ValidationException",
                          service_message="Operation not allowed", http_status_code=400)
    with pytest.raises(ClientError, match="Operation not allowed"):
        client.invoke_structured("test prompt", DummySchema)


def test_bedrock_truncated_response_rejected(runtime_stub):
    client, stub = runtime_stub
    stub.add_response("converse", converse_response('{"summary":"test summary","confidence":0.9}', stop_reason="max_tokens"))
    with pytest.raises(ValueError, match="incomplete or blocked"):
        client.invoke_structured("test prompt", DummySchema)


@pytest.mark.parametrize("response, error", [("not JSON", ValueError), ('{"summary":"missing confidence"}', ValidationError)])
def test_bad_model_output_rejected(runtime_stub, response, error):
    client, stub = runtime_stub
    stub.add_response("converse", converse_response(response))
    with pytest.raises(error):
        client.invoke_structured("test prompt", DummySchema)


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
