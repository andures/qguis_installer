import sys
from pathlib import Path
from typing import Optional


def reload_plugin(plugin_name: str) -> None:
    """Unload → clear sys.modules cache → load → start a QGIS plugin.

    Works whether the plugin is currently active or not.
    Raises RuntimeError if QGIS fails to load or start the plugin.
    """
    import qgis.utils

    if plugin_name in qgis.utils.active_plugins:
        qgis.utils.unloadPlugin(plugin_name)

    for key in list(sys.modules):
        if key == plugin_name or key.startswith(plugin_name + "."):
            del sys.modules[key]

    if not qgis.utils.loadPlugin(plugin_name):
        raise RuntimeError(f"Failed to load '{plugin_name}'")
    if not qgis.utils.startPlugin(plugin_name):
        raise RuntimeError(f"Failed to start '{plugin_name}'")


def get_installed_plugins(plugins_dir: Optional[Path] = None) -> list[str]:
    """Return sorted folder names of valid QGIS plugins in the plugins directory."""
    if plugins_dir is None:
        from qgis.core import QgsApplication
        plugins_dir = Path(QgsApplication.qgisSettingsDirPath()) / "python" / "plugins"
    if not plugins_dir.exists():
        return []
    return sorted(
        p.name
        for p in plugins_dir.iterdir()
        if p.is_dir() and (p / "metadata.txt").exists()
    )
