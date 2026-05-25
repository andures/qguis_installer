import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest

from github_installer.core.installer import install_from_zip


def _make_release_zip(tmp_path: Path, include_metadata: bool = True) -> Path:
    """Simulates a plugin release ZIP: my_plugin/metadata.txt"""
    zip_path = tmp_path / "release.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        if include_metadata:
            zf.writestr("my_plugin/metadata.txt", "[general]\nname=My Plugin\n")
        zf.writestr("my_plugin/__init__.py", "")
    return zip_path


def _make_branch_zip(tmp_path: Path, plugin_folder: str, include_metadata: bool = True) -> Path:
    """Simulates a GitHub branch ZIP: acme-repo-abc123/{plugin_folder}/..."""
    zip_path = tmp_path / "branch.zip"
    prefix = "acme-repo-abc123"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr(f"{prefix}/", "")
        zf.writestr(f"{prefix}/{plugin_folder}/", "")
        if include_metadata:
            zf.writestr(
                f"{prefix}/{plugin_folder}/metadata.txt",
                "[general]\nname=My Plugin\n",
            )
        zf.writestr(f"{prefix}/{plugin_folder}/__init__.py", "")
        zf.writestr(f"{prefix}/other_folder/README.md", "")
    return zip_path


def _patch_qgis(tmp_path: Path):
    return patch(
        "github_installer.core.installer.QgsApplication.qgisSettingsDirPath",
        return_value=str(tmp_path),
    )


# ------------------------------------------------------------------
# Release mode (no subfolder)
# ------------------------------------------------------------------

def test_install_valid_release_zip(tmp_path):
    zip_path = _make_release_zip(tmp_path)
    with _patch_qgis(tmp_path):
        result = install_from_zip(str(zip_path))
    assert result == "my_plugin"
    assert (tmp_path / "python" / "plugins" / "my_plugin" / "metadata.txt").exists()


def test_rejects_zip_without_metadata(tmp_path):
    zip_path = _make_release_zip(tmp_path, include_metadata=False)
    with _patch_qgis(tmp_path):
        with pytest.raises(ValueError, match="metadata.txt"):
            install_from_zip(str(zip_path))


# ------------------------------------------------------------------
# Developer mode (with subfolder)
# ------------------------------------------------------------------

def test_install_with_subfolder(tmp_path):
    zip_path = _make_branch_zip(tmp_path, "my_plugin")
    with _patch_qgis(tmp_path):
        result = install_from_zip(str(zip_path), subfolder="my_plugin")
    assert result == "my_plugin"
    plugin_dir = tmp_path / "python" / "plugins" / "my_plugin"
    assert (plugin_dir / "metadata.txt").exists()
    assert (plugin_dir / "__init__.py").exists()


def test_subfolder_does_not_extract_other_folders(tmp_path):
    zip_path = _make_branch_zip(tmp_path, "my_plugin")
    with _patch_qgis(tmp_path):
        install_from_zip(str(zip_path), subfolder="my_plugin")
    plugins_dir = tmp_path / "python" / "plugins"
    assert not (plugins_dir / "other_folder").exists()
    assert not (plugins_dir / "acme-repo-abc123").exists()


def test_subfolder_rejects_missing_metadata(tmp_path):
    zip_path = _make_branch_zip(tmp_path, "my_plugin", include_metadata=False)
    with _patch_qgis(tmp_path):
        with pytest.raises(ValueError, match="metadata.txt"):
            install_from_zip(str(zip_path), subfolder="my_plugin")


# ------------------------------------------------------------------
# Branch fallback mode (plugin_name — repo root is the plugin)
# ------------------------------------------------------------------

def _make_root_plugin_zip(tmp_path: Path, include_metadata: bool = True) -> Path:
    """Simulates a branch ZIP where the plugin lives at the repo root (e.g. tofpa)."""
    zip_path = tmp_path / "root_plugin.zip"
    prefix = "tofpa-main"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr(f"{prefix}/", "")
        if include_metadata:
            zf.writestr(f"{prefix}/metadata.txt", "[general]\nname=Tofpa\n")
        zf.writestr(f"{prefix}/__init__.py", "")
        zf.writestr(f"{prefix}/core/algorithm.py", "")
    return zip_path


def test_install_with_plugin_name_renames_dir(tmp_path):
    zip_path = _make_root_plugin_zip(tmp_path)
    with _patch_qgis(tmp_path):
        result = install_from_zip(str(zip_path), plugin_name="tofpa")
    assert result == "tofpa"
    plugin_dir = tmp_path / "python" / "plugins" / "tofpa"
    assert (plugin_dir / "metadata.txt").exists()
    assert (plugin_dir / "__init__.py").exists()
    assert (plugin_dir / "core" / "algorithm.py").exists()


def test_install_with_plugin_name_no_hyphenated_dir(tmp_path):
    zip_path = _make_root_plugin_zip(tmp_path)
    with _patch_qgis(tmp_path):
        install_from_zip(str(zip_path), plugin_name="tofpa")
    plugins_dir = tmp_path / "python" / "plugins"
    assert not (plugins_dir / "tofpa-main").exists()


def test_install_with_plugin_name_rejects_missing_metadata(tmp_path):
    zip_path = _make_root_plugin_zip(tmp_path, include_metadata=False)
    with _patch_qgis(tmp_path):
        with pytest.raises(ValueError, match="metadata.txt"):
            install_from_zip(str(zip_path), plugin_name="tofpa")


# ------------------------------------------------------------------
# Path traversal guard
# ------------------------------------------------------------------

def _make_traversal_zip(tmp_path: Path) -> Path:
    zip_path = tmp_path / "traversal.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("my_plugin/metadata.txt", "[general]\nname=Evil\n")
        zf.writestr("my_plugin/../../evil.txt", "pwned")
    return zip_path


def test_path_traversal_is_rejected(tmp_path):
    zip_path = _make_traversal_zip(tmp_path)
    with _patch_qgis(tmp_path):
        with pytest.raises(ValueError, match="[Pp]ath traversal"):
            install_from_zip(str(zip_path))
