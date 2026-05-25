"""Generate a distributable ZIP of the plugin.

Usage:  python scripts/package.py
Output: github_installer_v<version>.zip  (in repo root)
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent.parent
PLUGIN_DIR = ROOT / "github_installer"
EXCLUDE = {"__pycache__", ".pyc", ".pyo", ".pytest_cache"}


def package():
    version = _read_version()
    output = ROOT / f"github_installer_v{version}.zip"

    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(PLUGIN_DIR.rglob("*")):
            if any(ex in path.parts or path.suffix == ex for ex in EXCLUDE):
                continue
            if path.is_file():
                zf.write(path, path.relative_to(ROOT))

    print(f"Created: {output}")
    return output


def _read_version() -> str:
    for line in (PLUGIN_DIR / "metadata.txt").read_text().splitlines():
        if line.startswith("version="):
            return line.split("=", 1)[1].strip()
    return "0.0.0"


if __name__ == "__main__":
    package()
