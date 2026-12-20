"""HTTP boundary tests for pinned GitHub ingress and both real Strands agent turns."""
import asyncio
import base64
import hashlib
import json
import httpx
import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.agents.bedrock_client import BedrockClient
from backend.agents.repository_analysis import analyze_github_repository
from backend.agents.strands_supervisor import SupervisorAgent
from backend.repositories.github_client import GitHubClient, parse_github_url

COMMIT = "a" * 40
TREE = "b" * 40
SOURCE = b"def add(a: int, b: int):\n    return a + b\n"
BLOB = hashlib.sha1(f"blob {len(SOURCE)}\0".encode() + SOURCE).hexdigest()


def github_transport(*, private=False, truncated=False, corrupt=False):
    calls = []
    def handler(request):
        calls.append(request.url.path)
        assert request.url.host == "api.github.com"
        path = request.url.path
        root = "/repos/example/project"
        if path == root:
            data = {"private": private, "default_branch": "develop", "visibility": "private" if private else "public"}
        elif path == root + "/commits/develop":
            data = {"sha": COMMIT, "commit": {"tree": {"sha": TREE}}}
        elif path == root + "/git/trees/" + TREE:
            assert request.url.params["recursive"] == "1"
            data = {"truncated": truncated, "tree": [
                {"path": "src/add.py", "type": "blob", "mode": "100644", "size": len(SOURCE), "sha": BLOB},
                {"path": ".env", "type": "blob", "mode": "100644", "size": 20, "sha": "c"*40},
                {"path": "link.py", "type": "blob", "mode": "120000", "size": 20, "sha": "c"*40},
                {"path": "src/password.py", "type": "blob", "mode": "100644", "size": 20, "sha": "c"*40},
            ]}
        elif path == root + "/git/blobs/" + BLOB:
            data = {"sha": BLOB, "encoding": "base64", "content": base64.b64encode(b"wrong" if corrupt else SOURCE).decode()}
        else:
            pytest.fail(f"Unexpected GitHub request: {path}")
        return httpx.Response(200, json=data)
    return httpx.MockTransport(handler), calls


@pytest.mark.parametrize("url", ["https://evil.example/github.com/a/b", "https://github.com.evil/a/b", "https://github.com/a/b/tree/main", "http://github.com/a/b", "https://github.com/a/b?x=1", "https://github.com/a/.."])
def test_rejects_noncanonical_urls(url):
    with pytest.raises(ValueError):
        parse_github_url(url)


@pytest.mark.parametrize("params", [{"private": True}, {"truncated": True}, {"corrupt": True}])
def test_rejects_unsafe_or_unverifiable_snapshot(params):
    transport, calls = github_transport(**params)
    with pytest.raises(ValueError):
        asyncio.run(GitHubClient(transport=transport).get_snapshot("example", "project"))
    if params.get("private"):
        assert len(calls) == 1


def test_actual_strands_mantle_analysis_of_pinned_snapshot(monkeypatch):
    """Real SDK execution, fake HTTP only: no external inference or AWS charges."""
    transport, calls = github_transport()
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "test-only")
    monkeypatch.setenv("BEDROCK_BASE_URL", "https://bedrock-mantle.us-east-1.api.aws/v1")
    mantle_calls = []
    report = {"repository_id": "r1", "commit_sha": COMMIT, "competencies": [{
        "skill_id": "python", "skill_name": "Python", "category": "Programming", "confidence": 0.8,
        "verification_status": "verified", "evidence": [
            {"file_path": "src/add.py", "start_line": 1, "end_line": 2, "description": "Function", "attribution_status": "known"},
            {"file_path": "src/add.py", "start_line": 1, "end_line": 2, "description": "Duplicate"},
            {"file_path": "missing.py", "start_line": 1, "end_line": 2, "description": "Invented"},
        ]}]}
    def mantle(request):
        assert request.url.host == "bedrock-mantle.us-east-1.api.aws"
        assert request.url.path == "/v1/responses"
        payload = json.loads(request.content)
        assert payload["store"] is False
        assert payload["model"] == "openai.gpt-oss-120b"
        assert "src/add.py" in payload["input"]
        assert "untrusted" in payload["instructions"].lower()
        mantle_calls.append(payload)
        output = "Python function observations" if len(mantle_calls) == 1 else json.dumps(report)
        return httpx.Response(200, json={"status": "completed", "output": [
            {"type": "reasoning", "content": [{"type": "reasoning_text", "text": "do not include"}]},
            {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": output}]}
        ], "usage": {"input_tokens": 10, "output_tokens": 20, "total_tokens": 30}})
    real_async_client = httpx.AsyncClient
    def mantle_client(*args, **kwargs):
        if "base_url" not in kwargs:
            kwargs["transport"] = httpx.MockTransport(mantle)
        return real_async_client(*args, **kwargs)
    monkeypatch.setattr("backend.agents.bedrock_client.httpx.AsyncClient", mantle_client)
    client = BedrockClient(region_name="us-east-1", model_id="openai.gpt-oss-120b", api_mode="mantle")
    result, snapshot = asyncio.run(analyze_github_repository("r1", "https://github.com/example/project",
        github=GitHubClient(transport=transport), supervisor=SupervisorAgent(client)))
    assert len(mantle_calls) == 2
    assert mantle_calls[0]["max_output_tokens"] == 4096
    assert mantle_calls[1]["max_output_tokens"] == 8192
    assert "Python function observations" in mantle_calls[1]["input"]
    assert "do not include" not in mantle_calls[1]["input"]
    assert client.total_calls == 2 and client.token_usage == 60
    assert snapshot.commit_sha == COMMIT and snapshot.files == {"src/add.py": SOURCE.decode()}
    assert snapshot.eligible_files == 1
    assert len(calls) == 4
    assert result.commit_sha == COMMIT and result.overall_score == pytest.approx(66)
    skill = result.competencies[0]
    assert skill.verification_status == "provisional"
    assert len(skill.evidence) == 1 and skill.evidence[0].attribution_status == "unknown"


def test_unsafe_legacy_api_not_exposed():
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.post("/api/v1/repositories/import", json={"repository_url": "https://github.com/example/project"}).status_code == 404
        assert client.get("/api/v1/jobs/fake").status_code == 404


def test_public_curl_fallback_only_after_real_httpx_network_failure(monkeypatch):
    import subprocess
    import json
    import os

    seen = []
    def fake_run(cmd, **kwargs):
        seen.append((cmd, kwargs))
        assert cmd[0] == 'curl'
        assert '--http2' in cmd
        assert cmd[-1] == 'https://api.github.com/repos/example/project'
        assert 'GITHUB_TOKEN' not in kwargs['env']
        return subprocess.CompletedProcess(cmd, 0, json.dumps({
            'private': False, 'visibility': 'public', 'default_branch': 'develop'
        }), '')
    monkeypatch.setattr('backend.repositories.github_client.subprocess.run', fake_run)
    monkeypatch.setenv('GITHUB_TOKEN', 'DO_NOT_PRINT_TEST_TOKEN')
    monkeypatch.setenv('SKILLVAULT_GITHUB_CURL_FALLBACK', '1')
    class FailedHTTP:
        async def get(self, path, params=None):
            raise httpx.ReadTimeout('offline')
    metadata = asyncio.run(GitHubClient(token='test-only')._get(
        FailedHTTP(), '/repos/example/project'
    ))
    assert metadata['private'] is False
    assert len(seen) == 1

def test_curl_fallback_rejects_unsafe_endpoint():
    with pytest.raises(ValueError):
        asyncio.run(GitHubClient()._curl_public_get('/users/someone'))
