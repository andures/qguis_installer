from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtGui import QCloseEvent
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.downloader import DownloadThread
from ..core.github_resolver import resolve
from ..core.installer import get_plugins_dir, install_from_zip


# ---------------------------------------------------------------------------
# Background threads for the developer panel
# ---------------------------------------------------------------------------

class _FetchThread(QThread):
    """Fetches branches + top-level dirs for the default branch in one shot."""
    done = pyqtSignal(list, list)
    error = pyqtSignal(str)

    def __init__(self, owner: str, repo: str, parent=None):
        super().__init__(parent)
        self._owner = owner
        self._repo = repo

    def run(self):
        try:
            from ..core.branch_resolver import fetch_branches, fetch_top_level_dirs
            branches = fetch_branches(self._owner, self._repo)
            names = [b.name for b in branches]
            default = names[0] if names else "main"
            folders = fetch_top_level_dirs(self._owner, self._repo, default)
            self.done.emit(names, folders)
        except Exception as exc:
            self.error.emit(str(exc))


class _FetchFoldersThread(QThread):
    """Fetches top-level dirs for a specific branch."""
    done = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, owner: str, repo: str, branch: str, parent=None):
        super().__init__(parent)
        self._owner = owner
        self._repo = repo
        self._branch = branch

    def run(self):
        try:
            from ..core.branch_resolver import fetch_top_level_dirs
            self.done.emit(fetch_top_level_dirs(self._owner, self._repo, self._branch))
        except Exception as exc:
            self.error.emit(str(exc))


# ---------------------------------------------------------------------------
# Main dialog
# ---------------------------------------------------------------------------

class InstallerDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Install QGIS Plugin from GitHub")
        self.setMinimumWidth(520)

        self._download_thread: Optional[DownloadThread] = None
        self._fetch_thread: Optional[_FetchThread] = None
        self._fetch_folders_thread: Optional[_FetchFoldersThread] = None
        self._owner = ""
        self._repo = ""
        self._subfolder: Optional[str] = None
        self._plugin_name: Optional[str] = None
        self._staging_zip: Optional[Path] = None
        self._populating_branches = False

        # Fields saved for registry after each install
        self._record_source_url = ""
        self._record_mode = ""
        self._record_branch = ""

        self._setup_ui()
        self._refresh_reload_combo()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        # Mode toggle
        mode_row = QHBoxLayout()
        self._mode_releases = QRadioButton("Releases")
        self._mode_releases.setChecked(True)
        self._mode_developer = QRadioButton("Developer")
        self._mode_update = QRadioButton("Update")
        mode_row.addWidget(self._mode_releases)
        mode_row.addWidget(self._mode_developer)
        mode_row.addWidget(self._mode_update)
        mode_row.addStretch()
        layout.addLayout(mode_row)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep)

        # Panels (order matches radio button index)
        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_releases_panel())   # 0
        self._stack.addWidget(self._build_developer_panel())  # 1
        self._stack.addWidget(self._build_update_panel())     # 2
        layout.addWidget(self._stack)

        # Progress + status
        self._progress = QProgressBar()
        self._progress.setVisible(False)
        layout.addWidget(self._progress)

        self._status = QLabel("")
        self._status.setWordWrap(True)
        layout.addWidget(self._status)

        # Buttons
        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self._install_btn = btn_box.addButton("Install", QDialogButtonBox.ButtonRole.AcceptRole)
        self._install_btn.clicked.connect(self._start_install)
        btn_box.rejected.connect(self._on_cancel)
        layout.addWidget(btn_box)

        # Mode switching
        self._mode_releases.toggled.connect(lambda c: self._on_mode_changed(0) if c else None)
        self._mode_developer.toggled.connect(lambda c: self._on_mode_changed(1) if c else None)
        self._mode_update.toggled.connect(lambda c: self._on_mode_changed(2) if c else None)

    def _on_mode_changed(self, idx: int):
        self._stack.setCurrentIndex(idx)
        self._install_btn.setText("Update & Reload" if idx == 2 else "Install")
        if idx == 2:
            self._refresh_update_combo()

    def _build_releases_panel(self) -> QWidget:
        panel = QWidget()
        v = QVBoxLayout(panel)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(QLabel("GitHub URL:"))
        self._release_url = QLineEdit()
        self._release_url.setPlaceholderText(
            "https://github.com/user/repo   or   .../releases/tag/v1.0"
        )
        v.addWidget(self._release_url)
        v.addStretch()
        return panel

    def _build_developer_panel(self) -> QWidget:
        panel = QWidget()
        v = QVBoxLayout(panel)
        v.setContentsMargins(0, 0, 0, 0)

        v.addWidget(QLabel("GitHub Repository URL:"))
        url_row = QHBoxLayout()
        self._dev_url = QLineEdit()
        self._dev_url.setPlaceholderText("https://github.com/user/repo")
        url_row.addWidget(self._dev_url)
        self._fetch_btn = QPushButton("Fetch")
        self._fetch_btn.clicked.connect(self._on_fetch)
        url_row.addWidget(self._fetch_btn)
        v.addLayout(url_row)

        branch_row = QHBoxLayout()
        branch_row.addWidget(QLabel("Branch:"))
        self._branch_combo = QComboBox()
        self._branch_combo.setEnabled(False)
        self._branch_combo.currentTextChanged.connect(self._on_branch_changed)
        branch_row.addWidget(self._branch_combo, stretch=1)
        v.addLayout(branch_row)

        self._subfolder_check = QCheckBox("Install subfolder only")
        self._subfolder_check.toggled.connect(self._on_subfolder_toggled)
        v.addWidget(self._subfolder_check)

        folder_row = QHBoxLayout()
        folder_row.addWidget(QLabel("Folder:"))
        self._folder_combo = QComboBox()
        self._folder_combo.setEnabled(False)
        folder_row.addWidget(self._folder_combo, stretch=1)
        v.addLayout(folder_row)

        reload_sep = QFrame()
        reload_sep.setFrameShape(QFrame.Shape.HLine)
        v.addWidget(reload_sep)

        v.addWidget(QLabel("Reload installed plugin:"))
        reload_row = QHBoxLayout()
        self._reload_combo = QComboBox()
        reload_row.addWidget(self._reload_combo, stretch=1)
        self._reload_btn = QPushButton("Reload Plugin")
        self._reload_btn.clicked.connect(self._on_reload_clicked)
        reload_row.addWidget(self._reload_btn)
        v.addLayout(reload_row)

        v.addStretch()
        return panel

    def _build_update_panel(self) -> QWidget:
        panel = QWidget()
        v = QVBoxLayout(panel)
        v.setContentsMargins(0, 0, 0, 0)

        v.addWidget(QLabel("Plugin to update:"))
        self._update_combo = QComboBox()
        self._update_combo.currentTextChanged.connect(self._on_update_plugin_changed)
        v.addWidget(self._update_combo)

        self._update_info = QLabel("")
        self._update_info.setWordWrap(True)
        v.addWidget(self._update_info)

        v.addStretch()
        return panel

    # ------------------------------------------------------------------
    # Developer panel — fetch
    # ------------------------------------------------------------------

    def _on_fetch(self):
        from ..core.branch_resolver import parse_repo
        try:
            self._owner, self._repo = parse_repo(self._dev_url.text().strip())
        except ValueError as exc:
            self._status.setText(f"Error: {exc}")
            return

        self._fetch_btn.setEnabled(False)
        self._branch_combo.setEnabled(False)
        self._folder_combo.setEnabled(False)
        self._subfolder_check.setEnabled(False)
        self._status.setText("Fetching branches and folders…")

        self._fetch_thread = _FetchThread(self._owner, self._repo, self)
        self._fetch_thread.done.connect(self._on_fetch_done)
        self._fetch_thread.error.connect(self._on_fetch_error)
        self._fetch_thread.start()

    def _on_fetch_done(self, branches: list, folders: list):
        self._fetch_btn.setEnabled(True)
        self._subfolder_check.setEnabled(True)

        self._populating_branches = True
        self._branch_combo.clear()
        self._branch_combo.addItems(branches)
        self._branch_combo.setEnabled(True)
        self._populating_branches = False

        self._populate_folder_combo(folders)
        self._status.setText(f"Loaded {len(branches)} branch(es).")

    def _on_fetch_error(self, message: str):
        self._fetch_btn.setEnabled(True)
        self._status.setText(f"Error: {message}")

    def _on_branch_changed(self, branch: str):
        if self._populating_branches or not branch or not self._owner:
            return

        if self._fetch_folders_thread and self._fetch_folders_thread.isRunning():
            self._fetch_folders_thread.done.disconnect()
            self._fetch_folders_thread.error.disconnect()
            self._fetch_folders_thread.quit()
            self._fetch_folders_thread.wait()

        self._folder_combo.setEnabled(False)
        self._folder_combo.clear()
        self._fetch_folders_thread = _FetchFoldersThread(
            self._owner, self._repo, branch, self
        )
        self._fetch_folders_thread.done.connect(self._populate_folder_combo)
        self._fetch_folders_thread.error.connect(
            lambda msg: self._status.setText(f"Error loading folders: {msg}")
        )
        self._fetch_folders_thread.start()

    def _populate_folder_combo(self, folders: list):
        self._folder_combo.clear()
        self._folder_combo.addItems(sorted(folders))
        if self._subfolder_check.isChecked():
            self._folder_combo.setEnabled(True)

    def _on_subfolder_toggled(self, checked: bool):
        self._folder_combo.setEnabled(checked and self._folder_combo.count() > 0)

    # ------------------------------------------------------------------
    # Update panel
    # ------------------------------------------------------------------

    def _refresh_update_combo(self):
        from ..core.registry import load_registry
        try:
            registry = load_registry()
        except Exception:
            registry = {}
        current = self._update_combo.currentText()
        self._update_combo.clear()
        self._update_combo.addItems(sorted(registry.keys()))
        idx = self._update_combo.findText(current)
        if idx >= 0:
            self._update_combo.setCurrentIndex(idx)
        if not registry:
            self._update_info.setText("No plugins installed via GitHub Installer yet.")

    def _on_update_plugin_changed(self, plugin_name: str):
        if not plugin_name:
            self._update_info.setText("")
            return
        from ..core.registry import get_record
        try:
            record = get_record(plugin_name)
        except Exception:
            record = None
        if not record:
            self._update_info.setText("")
            return
        mode_labels = {
            "releases": "Latest release",
            "branch": f"Branch: {record.branch}",
            "branch_subfolder": f"Branch: {record.branch} / subfolder: {record.subfolder}",
        }
        self._update_info.setText(
            f"{record.source_url}\n{mode_labels.get(record.mode, record.mode)}"
        )

    # ------------------------------------------------------------------
    # Reload
    # ------------------------------------------------------------------

    def _refresh_reload_combo(self):
        try:
            from ..core.reloader import get_installed_plugins
            plugins = get_installed_plugins()
        except Exception:
            plugins = []
        current = self._reload_combo.currentText()
        self._reload_combo.clear()
        self._reload_combo.addItems(plugins)
        idx = self._reload_combo.findText(current)
        if idx >= 0:
            self._reload_combo.setCurrentIndex(idx)

    def _on_reload_clicked(self):
        plugin_name = self._reload_combo.currentText()
        if not plugin_name:
            self._status.setText("No plugin selected.")
            return
        try:
            from ..core.reloader import reload_plugin
            reload_plugin(plugin_name)
            self._status.setText(f"'{plugin_name}' reloaded successfully.")
        except Exception as exc:
            self._status.setText(f"Reload error: {exc}")

    # ------------------------------------------------------------------
    # Install / Update
    # ------------------------------------------------------------------

    def _start_install(self):
        if self._mode_releases.isChecked():
            self._start_releases_install()
        elif self._mode_developer.isChecked():
            self._start_developer_install()
        else:
            self._start_update()

    def _start_releases_install(self):
        url = self._release_url.text().strip()
        if not url:
            self._status.setText("Please enter a URL.")
            return
        self._install_btn.setEnabled(False)
        self._status.setText("Resolving release…")
        self._progress.setValue(0)
        self._progress.setVisible(False)
        try:
            release = resolve(url)
        except ValueError as exc:
            self._show_error(str(exc))
            return
        self._subfolder = None
        self._plugin_name = release.repo_name or None
        self._record_source_url = url
        self._record_mode = "releases"
        self._record_branch = ""
        self._status.setText(f"Downloading {release.tag_name}…")
        self._progress.setVisible(True)
        self._start_download(release.download_url())

    def _start_developer_install(self):
        if not self._owner:
            self._status.setText("Please fetch repo info first.")
            return
        branch = self._branch_combo.currentText()
        if not branch:
            self._status.setText("Please select a branch.")
            return

        from ..core.branch_resolver import branch_zip_url
        self._subfolder = (
            self._folder_combo.currentText()
            if self._subfolder_check.isChecked() and self._folder_combo.currentText()
            else None
        )
        self._plugin_name = self._repo if not self._subfolder else None
        self._record_source_url = self._dev_url.text().strip()
        self._record_mode = "branch_subfolder" if self._subfolder else "branch"
        self._record_branch = branch

        self._install_btn.setEnabled(False)
        label = f"branch '{branch}'" + (f" / {self._subfolder}" if self._subfolder else "")
        self._status.setText(f"Downloading {label}…")
        self._progress.setValue(0)
        self._progress.setVisible(True)
        self._start_download(branch_zip_url(self._owner, self._repo, branch))

    def _start_update(self):
        plugin_name = self._update_combo.currentText()
        if not plugin_name:
            self._status.setText("No plugin selected.")
            return

        from ..core.registry import get_record
        record = get_record(plugin_name)
        if not record:
            self._status.setText(f"No install record found for '{plugin_name}'.")
            return

        self._record_source_url = record.source_url
        self._record_mode = record.mode
        self._record_branch = record.branch

        self._install_btn.setEnabled(False)
        self._status.setText(f"Resolving '{plugin_name}'…")
        self._progress.setValue(0)
        self._progress.setVisible(True)

        try:
            if record.mode == "releases":
                release = resolve(record.source_url)
                download_url = release.download_url()
                self._subfolder = None
                self._plugin_name = release.repo_name or None
            else:
                from ..core.branch_resolver import parse_repo, branch_zip_url
                owner, repo = parse_repo(record.source_url)
                download_url = branch_zip_url(owner, repo, record.branch)
                self._subfolder = record.subfolder or None
                self._plugin_name = record.plugin_name if not self._subfolder else None
        except ValueError as exc:
            self._show_error(str(exc))
            return

        self._status.setText(f"Downloading update for '{plugin_name}'…")
        self._start_download(download_url)

    def _start_download(self, url: str):
        self._staging_zip = get_plugins_dir() / ".gh_downloads" / "download.zip"
        self._download_thread = DownloadThread(url, self._staging_zip, self)
        self._download_thread.progress.connect(self._progress.setValue)
        self._download_thread.finished.connect(self._on_download_done)
        self._download_thread.error.connect(self._show_error)
        self._download_thread.start()

    def _on_download_done(self, zip_path: str):
        self._status.setText("Installing…")
        try:
            plugin_name = install_from_zip(
                zip_path, subfolder=self._subfolder, plugin_name=self._plugin_name
            )
        except Exception as exc:
            self._show_error(str(exc))
            return
        finally:
            self._cleanup_staging()

        self._save_install_record(plugin_name)
        self._progress.setValue(100)

        if self._mode_update.isChecked():
            try:
                from ..core.reloader import reload_plugin
                reload_plugin(plugin_name)
                self._status.setText(f"'{plugin_name}' updated and reloaded.")
            except Exception as exc:
                self._status.setText(f"Updated but reload failed: {exc}")
            self._install_btn.setEnabled(True)

        elif self._mode_developer.isChecked():
            self._install_btn.setEnabled(True)
            self._refresh_reload_combo()
            idx = self._reload_combo.findText(plugin_name)
            if idx >= 0:
                self._reload_combo.setCurrentIndex(idx)
            self._status.setText(
                f"'{plugin_name}' installed. Select it above and click Reload Plugin."
            )

        else:
            QMessageBox.information(
                self,
                "Plugin Installed",
                f"'{plugin_name}' installed successfully.\n\n"
                "Go to Plugins → Manage and Install Plugins to enable it,\n"
                "then restart QGIS.",
            )
            self.accept()

    def _save_install_record(self, plugin_name: str) -> None:
        if not self._record_source_url or not self._record_mode:
            return
        from ..core.registry import save_record
        from ..models.install_record import InstallRecord
        try:
            save_record(InstallRecord(
                plugin_name=plugin_name,
                source_url=self._record_source_url,
                mode=self._record_mode,
                branch=self._record_branch,
                subfolder=self._subfolder or "",
            ))
        except Exception:
            pass  # registry failure is non-fatal

    def _on_cancel(self):
        if self._download_thread and self._download_thread.isRunning():
            self._download_thread.cancel()
            self._download_thread.wait()
        self._cleanup_staging()
        self.reject()

    def _show_error(self, message: str):
        self._install_btn.setEnabled(True)
        self._progress.setVisible(False)
        self._cleanup_staging()
        self._status.setText(f"Error: {message}")

    def _cleanup_staging(self):
        if self._staging_zip and self._staging_zip.exists():
            try:
                self._staging_zip.unlink()
            except OSError:
                pass
        self._staging_zip = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def closeEvent(self, event: QCloseEvent):
        for thread in (self._download_thread, self._fetch_thread, self._fetch_folders_thread):
            if thread and thread.isRunning():
                thread.quit()
                thread.wait()
        self._cleanup_staging()
        super().closeEvent(event)
