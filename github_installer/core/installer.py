import zipfile
from pathlib import Path
from typing import Optional

from qgis.core import QgsApplication


def get_plugins_dir() -> Path:
    return Path(QgsApplication.qgisSettingsDirPath()) / "python" / "plugins"


def install_from_zip(
    zip_path: str,
    subfolder: Optional[str] = None,
    plugin_name: Optional[str] = None,
) -> str:
    """Extract plugin ZIP into the QGIS plugins directory.

    subfolder:   extract only that folder from a branch ZIP (developer mode with folder).
    plugin_name: rename the top-level prefix to this name (branch fallback — avoids
                 invalid identifiers like 'tofpa-main' when the repo root is the plugin).
    Neither:     classic release ZIP, folder name taken from the ZIP itself.

    Returns the installed plugin folder name.
    Raises ValueError if metadata.txt is not found or a path traversal is detected.
    """
    plugins_dir = get_plugins_dir()
    plugins_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path) as zf:
        if subfolder:
            return _install_subfolder(zf, subfolder, plugins_dir)
        if plugin_name:
            return _install_as_name(zf, plugin_name, plugins_dir)
        plugin_root = _find_plugin_root(zf)
        _extract_safe(zf, plugins_dir)
        return plugin_root


def _safe_dest(base: Path, relative: str) -> Path:
    dest = (base / relative).resolve()
    if not str(dest).startswith(str(base.resolve())):
        raise ValueError(f"Path traversal detected in ZIP entry: {relative!r}")
    return dest


def _extract_safe(zf: zipfile.ZipFile, dest_dir: Path) -> None:
    for name in zf.namelist():
        dest = _safe_dest(dest_dir, name)
        if name.endswith("/"):
            dest.mkdir(parents=True, exist_ok=True)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(zf.read(name))


def _install_as_name(zf: zipfile.ZipFile, plugin_name: str, plugins_dir: Path) -> str:
    """Extract entire ZIP content (stripping top-level prefix) into plugins_dir/{plugin_name}/."""
    prefix = _find_zip_prefix(zf)

    if f"{prefix}metadata.txt" not in zf.namelist():
        raise ValueError(
            "Repository root does not contain metadata.txt — not a valid QGIS plugin"
        )

    dest_dir = plugins_dir / plugin_name
    dest_dir.mkdir(parents=True, exist_ok=True)

    for name in zf.namelist():
        if not name.startswith(prefix) or name == prefix:
            continue
        relative = name[len(prefix):]
        if not relative:
            continue
        dest = _safe_dest(dest_dir, relative)
        if name.endswith("/"):
            dest.mkdir(parents=True, exist_ok=True)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(zf.read(name))

    return plugin_name


def _install_subfolder(zf: zipfile.ZipFile, subfolder: str, plugins_dir: Path) -> str:
    """Extract {github_prefix}/{subfolder}/ → plugins_dir/{subfolder}/."""
    prefix = _find_zip_prefix(zf)
    source_prefix = f"{prefix}{subfolder}/"

    if f"{source_prefix}metadata.txt" not in zf.namelist():
        raise ValueError(
            f"Folder '{subfolder}' does not contain metadata.txt — not a valid QGIS plugin"
        )

    dest_dir = plugins_dir / subfolder
    dest_dir.mkdir(parents=True, exist_ok=True)

    for name in zf.namelist():
        if not name.startswith(source_prefix) or name == source_prefix:
            continue
        relative = name[len(source_prefix):]
        if not relative:
            continue
        dest = _safe_dest(dest_dir, relative)
        if name.endswith("/"):
            dest.mkdir(parents=True, exist_ok=True)
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(zf.read(name))

    return subfolder


def _find_zip_prefix(zf: zipfile.ZipFile) -> str:
    """Return the top-level prefix in a GitHub branch ZIP (e.g. 'owner-repo-abc123/')."""
    for name in zf.namelist():
        parts = Path(name).parts
        if parts:
            return parts[0] + "/"
    return ""


def _find_plugin_root(zf: zipfile.ZipFile) -> str:
    """Return the top-level folder name that contains metadata.txt."""
    for name in zf.namelist():
        parts = Path(name).parts
        if len(parts) == 2 and parts[1] == "metadata.txt":
            return parts[0]
    raise ValueError("ZIP does not contain a valid QGIS plugin (missing metadata.txt)")
