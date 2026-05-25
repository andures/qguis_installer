import json
import re
import urllib.request
from urllib.error import HTTPError

from ..models.release import GitHubRelease, ReleaseAsset

_API_BASE = "https://api.github.com"
_REPO_RE = re.compile(
    r"github\.com/(?P<owner>[^/]+)/(?P<repo>[^/?#]+)"
    r"(?:/releases/tag/(?P<tag>[^/?#]+))?"
)


def resolve(url: str) -> GitHubRelease:
    """Parse a GitHub URL and return the resolved GitHubRelease.

    Accepts:
      - https://github.com/owner/repo                        → latest release, or default branch if no releases
      - https://github.com/owner/repo/releases/tag/v1.0     → specific release
    """
    match = _REPO_RE.search(url.strip())
    if not match:
        raise ValueError(f"Not a recognized GitHub URL: {url}")

    owner = match.group("owner")
    repo = match.group("repo").rstrip("/")
    tag = match.group("tag")

    if tag:
        api_url = f"{_API_BASE}/repos/{owner}/{repo}/releases/tags/{tag}"
        return _fetch_release(api_url)

    try:
        return _fetch_release(f"{_API_BASE}/repos/{owner}/{repo}/releases/latest")
    except ValueError:
        return _fetch_default_branch(owner, repo)


def _get_json(url: str, req: urllib.request.Request):
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read()
    except HTTPError as exc:
        if exc.code == 404:
            raise ValueError("No release found at the given URL") from exc
        if exc.code in (403, 429):
            raise ValueError(
                "GitHub API rate limit exceeded — wait a moment and retry"
            ) from exc
        raise ValueError(f"GitHub API error: HTTP {exc.code}") from exc

    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Invalid response from GitHub API") from exc


def _fetch_release(api_url: str) -> GitHubRelease:
    req = urllib.request.Request(
        api_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "QGIS-GitHub-Installer",
        },
    )
    data = _get_json(api_url, req)

    assets = [
        ReleaseAsset(
            name=a["name"],
            download_url=a["browser_download_url"],
            content_type=a.get("content_type", ""),
            size=a.get("size", 0),
        )
        for a in data.get("assets", [])
    ]

    return GitHubRelease(
        tag_name=data["tag_name"],
        name=data.get("name") or data["tag_name"],
        zipball_url=data["zipball_url"],
        assets=assets,
    )


def _fetch_default_branch(owner: str, repo: str) -> GitHubRelease:
    """Fall back to the repo's default branch archive when no releases exist."""
    url = f"{_API_BASE}/repos/{owner}/{repo}"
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
            raise ValueError(f"Repository '{owner}/{repo}' not found") from exc
        if exc.code in (403, 429):
            raise ValueError(
                "GitHub API rate limit exceeded — wait a moment and retry"
            ) from exc
        raise ValueError(f"GitHub API error: HTTP {exc.code}") from exc

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Invalid response from GitHub API") from exc

    branch = data.get("default_branch", "main")
    zip_url = f"https://github.com/{owner}/{repo}/archive/refs/heads/{branch}.zip"
    return GitHubRelease(
        tag_name=branch,
        name=f"Default branch ({branch})",
        zipball_url=zip_url,
        repo_name=repo,
    )
