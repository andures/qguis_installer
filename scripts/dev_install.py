"""Symlink the plugin into the active QGIS profile for local development.

Usage:  python scripts/dev_install.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
PLUGIN_SRC = ROOT / "github_installer"


def _profile_dir() -> Path:
    if sys.platform == "win32":
        return (
            Path(os.environ["APPDATA"])
            / "QGIS" / "QGIS3" / "profiles" / "default"
        )
    if sys.platform == "darwin":
        return (
            Path.home()
            / "Library" / "Application Support"
            / "QGIS" / "QGIS3" / "profiles" / "default"
        )
    return Path.home() / ".local" / "share" / "QGIS" / "QGIS3" / "profiles" / "default"


def main():
    plugins_dir = _profile_dir() / "python" / "plugins"
    plugins_dir.mkdir(parents=True, exist_ok=True)

    link = plugins_dir / PLUGIN_SRC.name
    if link.exists() or link.is_symlink():
        if not link.is_symlink():
            print(f"ERROR: {link} exists and is a real directory, not a symlink.")
            print("Remove it manually before running this script.")
            sys.exit(1)
        link.unlink()

    link.symlink_to(PLUGIN_SRC, target_is_directory=True)
    print(f"Linked:  {link}")
    print(f"  -> {PLUGIN_SRC}")
    print("\nRestart QGIS and enable 'GitHub Plugin Installer' in the Plugin Manager.")


if __name__ == "__main__":
    main()
