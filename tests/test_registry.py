from pathlib import Path
from unittest.mock import patch

import pytest

from github_installer.core.registry import (
    get_record,
    load_registry,
    remove_record,
    save_record,
)
from github_installer.models.install_record import InstallRecord


def _patch_plugins_dir(tmp_path: Path):
    return patch("github_installer.core.registry.get_plugins_dir", return_value=tmp_path)


def _record(**kwargs) -> InstallRecord:
    defaults = {
        "plugin_name": "my_plugin",
        "source_url": "https://github.com/user/my_plugin",
        "mode": "releases",
    }
    return InstallRecord(**{**defaults, **kwargs})


def test_save_and_load(tmp_path):
    with _patch_plugins_dir(tmp_path):
        save_record(_record())
        result = load_registry()
    assert "my_plugin" in result
    assert result["my_plugin"].source_url == "https://github.com/user/my_plugin"
    assert result["my_plugin"].mode == "releases"


def test_load_missing_file_returns_empty(tmp_path):
    with _patch_plugins_dir(tmp_path):
        assert load_registry() == {}


def test_get_record_returns_entry(tmp_path):
    r = _record(plugin_name="tofpa", source_url="https://github.com/FLYGHT7/tofpa",
                mode="branch", branch="main")
    with _patch_plugins_dir(tmp_path):
        save_record(r)
        result = get_record("tofpa")
    assert result is not None
    assert result.branch == "main"


def test_get_record_missing_returns_none(tmp_path):
    with _patch_plugins_dir(tmp_path):
        assert get_record("nonexistent") is None


def test_save_overwrites_existing(tmp_path):
    with _patch_plugins_dir(tmp_path):
        save_record(_record(source_url="https://github.com/user/v1"))
        save_record(_record(source_url="https://github.com/user/v2"))
        result = get_record("my_plugin")
    assert result.source_url == "https://github.com/user/v2"


def test_remove_record(tmp_path):
    with _patch_plugins_dir(tmp_path):
        save_record(_record())
        remove_record("my_plugin")
        assert get_record("my_plugin") is None


def test_remove_nonexistent_is_noop(tmp_path):
    with _patch_plugins_dir(tmp_path):
        remove_record("nonexistent")  # must not raise


def test_load_corrupt_file_returns_empty(tmp_path):
    path = tmp_path / ".gh_downloads" / "registry.json"
    path.parent.mkdir(parents=True)
    path.write_text("not valid json {{{")
    with _patch_plugins_dir(tmp_path):
        assert load_registry() == {}


def test_save_sets_installed_at(tmp_path):
    r = _record()
    assert r.installed_at == ""
    with _patch_plugins_dir(tmp_path):
        save_record(r)
        result = get_record("my_plugin")
    assert result.installed_at != ""


def test_registry_file_is_valid_json(tmp_path):
    import json
    with _patch_plugins_dir(tmp_path):
        save_record(_record(mode="branch", branch="main"))
        path = tmp_path / ".gh_downloads" / "registry.json"
        data = json.loads(path.read_text())
    assert data["my_plugin"]["branch"] == "main"
