import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _plugins_dir(tmp_path: Path) -> Path:
    return tmp_path / "python" / "plugins"


def _make_plugin(base: Path, name: str, with_metadata: bool = True) -> Path:
    d = base / "python" / "plugins" / name
    d.mkdir(parents=True, exist_ok=True)
    if with_metadata:
        (d / "metadata.txt").write_text(f"[general]\nname={name}\n")
    return d


# ---------------------------------------------------------------------------
# get_installed_plugins
# ---------------------------------------------------------------------------

def test_get_installed_plugins_lists_valid_dirs(tmp_path):
    _make_plugin(tmp_path, "plugin_a")
    _make_plugin(tmp_path, "plugin_b")
    _make_plugin(tmp_path, "no_meta", with_metadata=False)

    from github_installer.core.reloader import get_installed_plugins
    result = get_installed_plugins(_plugins_dir(tmp_path))

    assert result == ["plugin_a", "plugin_b"]


def test_get_installed_plugins_excludes_no_metadata(tmp_path):
    _make_plugin(tmp_path, "no_meta", with_metadata=False)

    from github_installer.core.reloader import get_installed_plugins
    result = get_installed_plugins(_plugins_dir(tmp_path))

    assert result == []


# ---------------------------------------------------------------------------
# reload_plugin
# ---------------------------------------------------------------------------

def _setup_qgis_utils(active: list[str]):
    import qgis.utils
    qgis.utils.active_plugins = active
    qgis.utils.unloadPlugin = MagicMock()
    qgis.utils.loadPlugin = MagicMock(return_value=True)
    qgis.utils.startPlugin = MagicMock(return_value=True)
    return qgis.utils


def test_reload_unloads_if_active():
    utils = _setup_qgis_utils(["my_plugin"])

    from github_installer.core.reloader import reload_plugin
    reload_plugin("my_plugin")

    utils.unloadPlugin.assert_called_once_with("my_plugin")


def test_reload_skips_unload_if_inactive():
    utils = _setup_qgis_utils([])

    from github_installer.core.reloader import reload_plugin
    reload_plugin("my_plugin")

    utils.unloadPlugin.assert_not_called()


def test_reload_clears_sys_modules():
    _setup_qgis_utils([])
    sys.modules["my_plugin"] = MagicMock()
    sys.modules["my_plugin.core"] = MagicMock()
    sys.modules["my_plugin.gui"] = MagicMock()
    sys.modules["other_plugin"] = MagicMock()

    from github_installer.core.reloader import reload_plugin
    reload_plugin("my_plugin")

    assert "my_plugin" not in sys.modules
    assert "my_plugin.core" not in sys.modules
    assert "my_plugin.gui" not in sys.modules
    assert "other_plugin" in sys.modules  # untouched


def test_reload_raises_on_load_failure():
    utils = _setup_qgis_utils([])
    utils.loadPlugin = MagicMock(return_value=False)

    from github_installer.core.reloader import reload_plugin
    with pytest.raises(RuntimeError, match="Failed to load"):
        reload_plugin("my_plugin")


def test_reload_raises_on_start_failure():
    utils = _setup_qgis_utils([])
    utils.startPlugin = MagicMock(return_value=False)

    from github_installer.core.reloader import reload_plugin
    with pytest.raises(RuntimeError, match="Failed to start"):
        reload_plugin("my_plugin")
