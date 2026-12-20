"""GitHub client for repository metadata and file fetching."""

import os
import httpx
from typing import Dict, Any, List, Tuple
from . import __all__

def parse_github_url(url: str) -> Tuple[str, str]:
    if not url or "github.com/" not in url:
        raise ValueError(f"Invalid GitHub repository URL: {url}")
    parts = url.rstrip("/").split("github.com/")[-1].split("/")
    if len(parts) < 2:
        raise ValueError(f"Invalid GitHub repository URL structure: {url}")
    return parts[0], parts[1].split(".git")[0]

class GitHubClient:
    def __init__(self, token: str | None = None):
        self.token = token or os.getenv("GITHUB_TOKEN")
        self.headers = {
            "Accept": "vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28"
        }
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"

    async def get_repository_metadata(self, owner: str, repo: str) -> Dict[str, Any]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"https://api.github.com/repos/{owner}/{repo}", headers=self.headers, timeout=10.0)
            if resp.status_code != 200:
                raise RuntimeError(f"GitHub API error {resp.status_code}: {resp.text}")
            return resp.json()

    async def get_repository_files(self, owner: str, repo: str, per_page: int = 100) -> List[Dict[str, Any]]:
        async with httpx.AsyncClient() as client:
            files = []
            page = 1
            while True:
                resp = await client.get(
                    f"https://api.github.com/repos/{owner}/{repo}/contents",
                    headers=self.headers,
                    params={"page": page, "per_page": per_page},
                    timeout=10.0
                )
                if resp.status_code != 200:
                    raise RuntimeError(f"GitHub API error {resp.status_code}: {resp.text}")

                data = resp.json()
                files.extend(data)

                if resp.links.get("next"):
                    page += 1
                else:
                    break
            return files

    async def get_file_content(self, owner: str, repo: str, path: str) -> str:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"https://api.github.com/repos/{owner}/{repo}/contents/{path}",
                headers=self.headers,
                params={"ref": "main"},  # Could be improved to detect default branch
                timeout=10.0
            )
            if resp.status_code != 200:
                raise RuntimeError(f"GitHub API error {resp.status_code}: {resp.text}")

            data = resp.json()
            # GitHub returns base64 encoded content
            import base64
            return base64.b64decode(data["content"]).decode("utf-8")