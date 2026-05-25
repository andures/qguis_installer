import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .installer import get_plugins_dir
from ..models.install_record import InstallRecord


def _registry_path(plugins_dir: Optional[Path] = None) -> Path:
    base = plugins_dir if plugins_dir is not None else get_plugins_dir()
    return base / ".gh_downloads" / "registry.json"


def save_record(record: InstallRecord, plugins_dir: Optional[Path] = None) -> None:
    registry = load_registry(plugins_dir)
    if not record.installed_at:
        record.installed_at = datetime.now(timezone.utc).isoformat()
    registry[record.plugin_name] = record
    path = _registry_path(plugins_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({k: v.__dict__ for k, v in registry.items()}, fh, indent=2)


def load_registry(plugins_dir: Optional[Path] = None) -> dict[str, InstallRecord]:
    path = _registry_path(plugins_dir)
    if not path.exists():
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        return {k: InstallRecord(**v) for k, v in data.items()}
    except (json.JSONDecodeError, TypeError, KeyError):
        return {}


def get_record(plugin_name: str, plugins_dir: Optional[Path] = None) -> Optional[InstallRecord]:
    return load_registry(plugins_dir).get(plugin_name)


def remove_record(plugin_name: str, plugins_dir: Optional[Path] = None) -> None:
    registry = load_registry(plugins_dir)
    if plugin_name not in registry:
        return
    del registry[plugin_name]
    path = _registry_path(plugins_dir)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({k: v.__dict__ for k, v in registry.items()}, fh, indent=2)
