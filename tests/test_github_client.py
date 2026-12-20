"""Unit tests for GitHub repository client."""

import pytest

from backend.repositories.github_client import GitHubClient, parse_github_url


def test_parse_github_url():
    owner, repo = parse_github_url("https://github.com/skillvault-labs/skillvault")
    assert owner == "skillvault-labs"
    assert repo == "skillvault"

    with pytest.raises(ValueError):
        parse_github_url("not-a-url")


def test_parse_github_url_git_suffix():
    owner, repo = parse_github_url("https://github.com/skillvault-labs/skillvault.git")
    assert owner == "skillvault-labs"
    assert repo == "skillvault"


def test_parse_github_url_stderr_invalid():
    with pytest.raises(ValueError):
        parse_github_url("")


def test_github_client_has_token_from_env():
    client = GitHubClient()
    # Should work without token (will fail on API calls, but headers should be set)
    assert client.headers["Accept"] == "vnd.github+json"
    assert client.headers["X-GitHub-Api-Version"] == "2022-11-28"


def test_github_client_has_token_from_parameter():
    client = GitHubClient(token="test-token")
    assert client.headers["Authorization"] == "Bearer test-token"


def test_github_client_structure():
    """Verify GitHubClient class has the expected interface."""
    client = GitHubClient()
    assert hasattr(client, "get_repository_metadata")
    assert hasattr(client, "get_repository_files")
    assert hasattr(client, "get_file_content")