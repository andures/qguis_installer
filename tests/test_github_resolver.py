import json
from unittest.mock import MagicMock, patch

import pytest

from github_installer.core.github_resolver import resolve

_RELEASE = {
    "tag_name": "v1.2.0",
    "name": "Release 1.2.0",
    "zipball_url": "https://api.github.com/repos/user/plugin/zipball/v1.2.0",
    "assets": [
        {
            "name": "plugin.zip",
            "browser_download_url": "https://github.com/user/plugin/releases/download/v1.2.0/plugin.zip",
            "content_type": "application/zip",
            "size": 12345,
        }
    ],
}


def _mock_urlopen(payload: dict):
    resp = MagicMock()
    resp.read.return_value = json.dumps(payload).encode()
    resp.__enter__ = lambda s: s
    resp.__exit__ = MagicMock(return_value=False)
    return patch("urllib.request.urlopen", return_value=resp)


def test_parse_release_url():
    with _mock_urlopen(_RELEASE):
        release = resolve("https://github.com/user/plugin/releases/tag/v1.2.0")
    assert release.tag_name == "v1.2.0"


def test_parse_repo_url_resolves_latest():
    with _mock_urlopen(_RELEASE):
        release = resolve("https://github.com/user/plugin")
    assert release.tag_name == "v1.2.0"


def test_find_zip_asset():
    with _mock_urlopen(_RELEASE):
        release = resolve("https://github.com/user/plugin")
    assert release.zip_asset() is not None
    assert release.zip_asset().name == "plugin.zip"


def test_download_url_prefers_asset_over_zipball():
    with _mock_urlopen(_RELEASE):
        release = resolve("https://github.com/user/plugin")
    assert release.download_url() == _RELEASE["assets"][0]["browser_download_url"]


def test_invalid_url_raises():
    with pytest.raises(ValueError, match="Not a recognized GitHub URL"):
        resolve("https://example.com/not-github")


# ------------------------------------------------------------------
# No-releases fallback (default branch)
# ------------------------------------------------------------------

_REPO_INFO = {"default_branch": "main"}


def _mock_urlopen_sequence(payloads):
    """Mock urlopen to return different responses per call."""
    from urllib.error import HTTPError
    from unittest.mock import call

    responses = []
    for payload in payloads:
        if isinstance(payload, HTTPError):
            responses.append(payload)
        else:
            resp = MagicMock()
            resp.read.return_value = json.dumps(payload).encode()
            resp.__enter__ = lambda s: s
            resp.__exit__ = MagicMock(return_value=False)
            responses.append(resp)

    side_effects = []
    for r in responses:
        if isinstance(r, HTTPError):
            side_effects.append(r)
        else:
            side_effects.append(r)

    return patch("urllib.request.urlopen", side_effect=side_effects)


def test_fallback_to_default_branch_when_no_releases():
    from urllib.error import HTTPError
    not_found = HTTPError(url="", code=404, msg="Not Found", hdrs=None, fp=None)

    with _mock_urlopen_sequence([not_found, _REPO_INFO]):
        release = resolve("https://github.com/user/no-releases-repo")

    assert release.tag_name == "main"
    assert release.repo_name == "no-releases-repo"
    assert "main" in release.zipball_url


def test_fallback_sets_correct_zip_url():
    from urllib.error import HTTPError
    not_found = HTTPError(url="", code=404, msg="Not Found", hdrs=None, fp=None)
    repo_info = {"default_branch": "develop"}

    with _mock_urlopen_sequence([not_found, repo_info]):
        release = resolve("https://github.com/user/my-plugin")

    assert "develop" in release.zipball_url
    assert release.download_url() == release.zipball_url


def test_specific_tag_404_raises_without_fallback():
    from urllib.error import HTTPError
    not_found = HTTPError(url="", code=404, msg="Not Found", hdrs=None, fp=None)

    with patch("urllib.request.urlopen", side_effect=not_found):
        with pytest.raises(ValueError, match="No release found"):
            resolve("https://github.com/user/plugin/releases/tag/v9.9.9")


def test_rate_limit_raises_friendly_message():
    from urllib.error import HTTPError
    rate_limited = HTTPError(url="", code=403, msg="Forbidden", hdrs=None, fp=None)

    with patch("urllib.request.urlopen", side_effect=rate_limited):
        with pytest.raises(ValueError, match="rate limit"):
            resolve("https://github.com/user/plugin/releases/tag/v1.0")


def test_malformed_json_raises_friendly_message():
    resp = MagicMock()
    resp.read.return_value = b"not json {"
    resp.__enter__ = lambda s: s
    resp.__exit__ = MagicMock(return_value=False)

    with patch("urllib.request.urlopen", return_value=resp):
        with pytest.raises(ValueError, match="Invalid response"):
            resolve("https://github.com/user/plugin/releases/tag/v1.0")
