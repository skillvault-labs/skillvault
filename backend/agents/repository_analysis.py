"""Reusable analysis entrypoint for the authenticated canonical job worker."""
from backend.agents.strands_supervisor import SupervisorAgent
from backend.repositories.github_client import GitHubClient, parse_github_url


async def analyze_github_repository(repository_id, repository_url, *, github=None, supervisor=None):
    """Caller must verify ownership of repository_id before invoking this function."""
    owner, repo = parse_github_url(repository_url)
    github = github if github is not None else GitHubClient()
    supervisor = supervisor if supervisor is not None else SupervisorAgent()
    snapshot = await github.get_snapshot(owner, repo)
    report = await supervisor.analyze_repository_async(repository_id, snapshot.commit_sha, snapshot.files)
    return report, snapshot
