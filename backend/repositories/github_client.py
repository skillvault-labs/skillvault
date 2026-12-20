"""Bounded public GitHub ingestion pinned to an immutable commit tree."""
import asyncio
import base64
import hashlib
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import PurePosixPath
import logging
from urllib.parse import quote, urlsplit

import httpx

logger = logging.getLogger(__name__)

_IDENTIFIER = re.compile(r"[A-Za-z0-9_.-]+\Z")
_SHA = re.compile(r"[0-9a-f]{40}\Z")
_SOURCE_SUFFIXES = {".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go", ".rs", ".c", ".cpp", ".h", ".cs", ".rb", ".php", ".sql", ".sh", ".swift", ".kt", ".dart", ".html", ".css"}
_SKIP_DIRS = {"node_modules", "dist", "build", "vendor", "venv", "__pycache__", "target", "coverage", "fixtures"}


def _identifier(value):
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value) or value in (".", ".."):
        raise ValueError("Invalid GitHub repository identifier")
    return value


def _sha(value):
    if not isinstance(value, str) or not _SHA.fullmatch(value):
        raise ValueError("Expected a GitHub commit/tree/blob SHA")
    return value


def parse_github_url(url: str) -> tuple[str, str]:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc != "github.com" or parsed.query or parsed.fragment:
        raise ValueError("Expected a canonical https://github.com/owner/repo URL")
    parts = parsed.path.strip("/").split("/")
    if len(parts) != 2:
        raise ValueError("Expected a repository root URL")
    return _identifier(parts[0]), _identifier(parts[1].removesuffix(".git"))


@dataclass(frozen=True)
class RepositorySnapshot:
    default_branch: str
    commit_sha: str
    files: dict[str, str]
    eligible_files: int


class GitHubClient:
    def __init__(self, token: str | None = None, *, transport=None):
        self.token = token or os.getenv("GITHUB_TOKEN")
        self.headers = {"Accept": "vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"
        self._transport = transport

    def _http(self):
        return httpx.AsyncClient(
            base_url="https://api.github.com", headers=self.headers,
            transport=self._transport,
            timeout=httpx.Timeout(30.0, connect=8.0),
            follow_redirects=False,
            http2=True,
            trust_env=False,
        )

    @staticmethod
    def _root(owner, repo):
        return f"/repos/{_identifier(owner)}/{_identifier(repo)}"


    async def _curl_public_get(self, path, params=None):
        """Fallback only for public GitHub API GETs; curl is reliable on some macOS networks.

        Restricts host and URL path to the already validated /repos scope.
        Does not pass secrets to command-line arguments, URL, logs, or subprocess env.
        GitHub's own public API is all that is needed to assess public repositories.
        """
        from urllib.parse import urlencode
        import json

        if not isinstance(path, str) or not path.startswith('/repos/') or '?' in path or '#' in path:
            raise ValueError('Invalid GitHub API path')
        segments = path.split('/')[2:]
        if len(segments) < 2 or not _IDENTIFIER.fullmatch(segments[0]) or not _IDENTIFIER.fullmatch(segments[1]):
            raise ValueError('Invalid GitHub API repository identifiers')
        if any(segment in ('', '.', '..') for segment in segments):
            raise ValueError('Invalid GitHub API path segment')
        encoded_query = urlencode(params or {})
        url = 'https://api.github.com' + path + (('?' + encoded_query) if encoded_query else '')
        # The generated URL is restricted to api.github.com; never allow redirects.
        cmd = [
            'curl', '-4', '--http2', '--silent', '--show-error', '--fail',
            '--connect-timeout', '5', '--max-time', '20', '--retry', '1',
            '-H', 'Accept: application/vnd.github+json',
            '-H', 'X-GitHub-Api-Version: 2022-11-28',
            url,
        ]
        try:
            result = await asyncio.to_thread(
                subprocess.run, cmd, capture_output=True, text=True, timeout=26,
                env={k: v for k, v in os.environ.items() if k not in (
                    'GITHUB_TOKEN', 'GH_TOKEN', 'AWS_BEARER_TOKEN_BEDROCK',
                    'AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY', 'AWS_SESSION_TOKEN',
                )},
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError('Public GitHub curl fallback did not complete') from exc
        if result.returncode != 0:
            raise RuntimeError(f'Public GitHub curl fallback failed (exit {result.returncode})')
        try:
            result_json = json.loads(result.stdout)
        except (ValueError, UnicodeError) as exc:
            raise RuntimeError('Invalid JSON from public GitHub API') from exc
        if not isinstance(result_json, (dict, list)):
            raise RuntimeError('Unexpected public GitHub response structure')
        return result_json

    async def _get(self, http, path, params=None):
        if self._transport is None and os.getenv('SKILLVAULT_GITHUB_PREFER_CURL') == '1':
            return await self._curl_public_get(path, params)
        # Retry transient network failures, but never retry authorization failures.
        for attempt in range(3):
            try:
                logger.info("GitHub request: %s (attempt %d/3)", path, attempt + 1)
                response = await http.get(path, params=params)
                if response.status_code in (429, 500, 502, 503, 504):
                    if attempt < 2:
                        await asyncio.sleep(1 + attempt)
                        continue
                if response.status_code != 200:
                    raise RuntimeError(f"GitHub API error {response.status_code} at {path}")
                return response.json()
            except (httpx.ConnectTimeout, httpx.ReadTimeout, httpx.ConnectError, httpx.ReadError) as exc:
                logger.warning("GitHub %s failed (%s; attempt %d/3)", path, type(exc).__name__, attempt + 1)
                if attempt == 2:
                    if self._transport is None and os.getenv('SKILLVAULT_GITHUB_CURL_FALLBACK', '1') == '1':
                        logger.warning('GitHub HTTPX unavailable for %s; using bounded public curl GET', path)
                        return await self._curl_public_get(path, params)
                    raise
                await asyncio.sleep(1 + attempt)
        raise RuntimeError(f"GitHub API request exhausted retries: {path}")

    async def get_repository_metadata(self, owner, repo):
        async with self._http() as http:
            return await self._get(http, self._root(owner, repo))

    async def _resolve(self, http, owner, repo, ref=None):
        root = self._root(owner, repo)
        meta = await self._get(http, root)
        # A server token must never let a candidate import somebody else's private repository.
        if meta.get("private") is not False or meta.get("visibility", "public") != "public":
            raise ValueError("Only public repositories are supported by this importer")
        branch = meta.get("default_branch")
        if not isinstance(branch, str) or not branch:
            raise ValueError("GitHub did not return a default branch")
        commit = await self._get(http, f"{root}/commits/{quote(ref or branch, safe='')}")
        commit_sha = _sha(commit["sha"])
        if ref and _SHA.fullmatch(ref) and ref != commit_sha:
            raise ValueError("GitHub resolved a different commit")
        tree_sha = _sha(commit["commit"]["tree"]["sha"])
        return root, branch, commit_sha, tree_sha

    async def _tree(self, http, root, tree_sha):
        tree = await self._get(http, f"{root}/git/trees/{tree_sha}", {"recursive": "1"})
        if tree.get("truncated"):
            raise ValueError("Repository tree is too large for bounded analysis")
        return tree["tree"]

    @staticmethod
    def _eligible(entry):
        if entry.get("type") != "blob" or entry.get("mode") not in ("100644", "100755"):
            return False  # exclude symlinks and submodules
        path = PurePosixPath(entry["path"])
        if path.is_absolute() or any(p.startswith(".") or p.lower() in _SKIP_DIRS for p in path.parts):
            return False
        if any(word in path.name.lower() for word in ("secret", "credential", "private_key", "token", "password")):
            return False
        return path.suffix.lower() in _SOURCE_SUFFIXES and 0 < entry.get("size", 0) <= 65536

    async def _blob(self, http, root, sha):
        sha = _sha(sha)
        blob = await self._get(http, f"{root}/git/blobs/{sha}")
        if blob.get("encoding") != "base64" or blob.get("sha") != sha:
            raise ValueError("Unexpected GitHub blob response")
        raw = base64.b64decode("".join(blob["content"].split()), validate=True)
        # Verify the actual bytes against the pinned tree's Git object ID.
        actual = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
        if actual != sha or len(raw) > 65536:
            raise ValueError("GitHub blob integrity or size check failed")
        return raw.decode("utf-8")

    async def get_snapshot(self, owner, repo, *, commit_sha=None, max_files=5):
        if not 1 <= max_files <= 20:
            raise ValueError("Invalid source file budget")
        async with self._http() as http:
            root, branch, resolved, tree_sha = await self._resolve(http, owner, repo, commit_sha)
            entries = [e for e in await self._tree(http, root, tree_sha) if self._eligible(e)]
            # Prefer implementation files over tests, then stable path ordering.
            entries.sort(key=lambda e: ("test" in e['path'].lower(), e['path']))
            files = {}
            for entry in entries[:max_files]:
                try:
                    files[entry["path"]] = await self._blob(http, root, entry["sha"])
                except UnicodeDecodeError:
                    continue
            if not files:
                raise ValueError("No eligible text source files in repository snapshot")
            return RepositorySnapshot(branch, resolved, files, len(entries))

    async def get_repository_files(self, owner, repo, per_page=100):
        async with self._http() as http:
            root, _, _, tree_sha = await self._resolve(http, owner, repo)
            return [{**e, "type": "file"} for e in await self._tree(http, root, tree_sha) if self._eligible(e)]

    async def get_file_content(self, owner, repo, path, default_branch=None):
        async with self._http() as http:
            root, _, _, tree_sha = await self._resolve(http, owner, repo, default_branch)
            for entry in await self._tree(http, root, tree_sha):
                if entry["path"] == path and self._eligible(entry):
                    return await self._blob(http, root, entry["sha"])
            raise ValueError("Source file not in eligible pinned tree")
