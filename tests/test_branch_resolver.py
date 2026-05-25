import json
from unittest.mock import MagicMock, patch

import pytest

from github_installer.core.branch_resolver import (
    branch_zip_url,
    fetch_branches,
    fetch_top_level_dirs,
    parse_repo,
)

_BRANCHES_PAYLOAD = [
    {"name": "main", "commit": {"sha": "abc123"}},
    {"name": "develop", "commit": {"sha": "def456"}},
]

_TREE_PAYLOAD = {
    "tree": [
        {"path": "my_plugin", "type": "tree"},
        {"path": "docs", "type": "tree"},
        {"path": "README.md", "type": "blob"},
        {"path": "setup.py", "type": "blob"},
    ]
}


def _mock_urlopen(payload):
    resp = MagicMock()
    resp.read.return_value = json.dumps(payload).encode()
    resp.__enter__ = lambda s: s
    resp.__exit__ = MagicMock(return_value=False)
    return patch("urllib.request.urlopen", return_value=resp)


def test_parse_repo_extracts_owner_and_repo():
    owner, repo = parse_repo("https://github.com/acme/my-plugin")
    assert owner == "acme"
    assert repo == "my-plugin"


def test_parse_repo_raises_on_non_github():
    with pytest.raises(ValueError, match="Not a recognized GitHub URL"):
        parse_repo("https://gitlab.com/user/repo")


def test_fetch_branches_returns_branch_list():
    with _mock_urlopen(_BRANCHES_PAYLOAD):
        branches = fetch_branches("user", "repo")
    assert len(branches) == 2
    assert branches[0].name == "main"
    assert branches[0].sha == "abc123"


def test_fetch_top_level_dirs_filters_blobs():
    with _mock_urlopen(_TREE_PAYLOAD):
        dirs = fetch_top_level_dirs("user", "repo", "main")
    assert dirs == ["my_plugin", "docs"]
    assert "README.md" not in dirs


def test_branch_zip_url_format():
    url = branch_zip_url("acme", "my-plugin", "main")
    assert url == "https://github.com/acme/my-plugin/archive/refs/heads/main.zip"


def test_branch_zip_url_with_slash_in_branch():
    url = branch_zip_url("acme", "my-plugin", "feature/dev")
    assert url == "https://github.com/acme/my-plugin/archive/refs/heads/feature/dev.zip"
