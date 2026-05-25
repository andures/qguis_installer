import json
import re
import urllib.request
from urllib.error import HTTPError

from ..models.branch import BranchInfo

_API_BASE = "https://api.github.com"
_REPO_RE = re.compile(r"github\.com/(?P<owner>[^/]+)/(?P<repo>[^/?#]+)")


def parse_repo(url: str) -> tuple[str, str]:
    """Extract (owner, repo) from a GitHub URL."""
    match = _REPO_RE.search(url.strip())
    if not match:
        raise ValueError(f"Not a recognized GitHub URL: {url}")
    return match.group("owner"), match.group("repo").rstrip("/")


def fetch_branches(owner: str, repo: str) -> list[BranchInfo]:
    """Return all branches for a repo (up to 100)."""
    data = _get_json(f"{_API_BASE}/repos/{owner}/{repo}/branches?per_page=100")
    return [BranchInfo(name=b["name"], sha=b["commit"]["sha"]) for b in data]


def fetch_top_level_dirs(owner: str, repo: str, branch: str) -> list[str]:
    """Return folder names at the root of the repo for the given branch."""
    data = _get_json(f"{_API_BASE}/repos/{owner}/{repo}/git/trees/{branch}")
    return [item["path"] for item in data.get("tree", []) if item["type"] == "tree"]


def branch_zip_url(owner: str, repo: str, branch: str) -> str:
    return f"https://github.com/{owner}/{repo}/archive/refs/heads/{branch}.zip"


def _get_json(url: str):
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "QGIS-GitHub-Installer",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read()
    except HTTPError as exc:
        if exc.code == 404:
            raise ValueError("Repository or branch not found") from exc
        if exc.code in (403, 429):
            raise ValueError(
                "GitHub API rate limit exceeded — wait a moment and retry"
            ) from exc
        raise ValueError(f"GitHub API error: HTTP {exc.code}") from exc

    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Invalid response from GitHub API") from exc
