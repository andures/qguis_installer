import urllib.request
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal


class DownloadThread(QThread):
    progress = pyqtSignal(int)   # 0-100
    finished = pyqtSignal(str)   # absolute path to downloaded ZIP
    error = pyqtSignal(str)

    def __init__(self, url: str, dest: Path, parent=None):
        super().__init__(parent)
        self._url = url
        self._dest = dest
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            self._dest.parent.mkdir(parents=True, exist_ok=True)
            req = urllib.request.Request(
                self._url,
                headers={"User-Agent": "QGIS-GitHub-Installer"},
            )
            with urllib.request.urlopen(req, timeout=30) as resp, open(self._dest, "wb") as fh:
                total = int(resp.headers.get("Content-Length", 0))
                downloaded = 0
                while not self._cancelled:
                    chunk = resp.read(8192)
                    if not chunk:
                        break
                    fh.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        self.progress.emit(int(downloaded / total * 100))

            if not self._cancelled:
                self.finished.emit(str(self._dest))
        except Exception as exc:
            self.error.emit(str(exc))
