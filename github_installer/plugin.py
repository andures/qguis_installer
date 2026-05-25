from PyQt6.QtGui import QAction, QIcon
from qgis.gui import QgisInterface


class GithubInstallerPlugin:
    def __init__(self, iface: QgisInterface):
        self.iface = iface
        self.action: QAction | None = None
        self._dialog = None

    def initGui(self):
        import os
        icon_path = os.path.join(os.path.dirname(__file__), "resources", "icons", "icon.png")
        self.action = QAction(QIcon(icon_path), "Install Plugin from GitHub", self.iface.mainWindow())
        self.action.triggered.connect(self._show_dialog)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu("&GitHub Installer", self.action)

    def unload(self):
        if self._dialog is not None:
            self._dialog.close()
            self._dialog = None
        self.iface.removeToolBarIcon(self.action)
        self.iface.removePluginMenu("&GitHub Installer", self.action)
        self.action = None

    def _show_dialog(self):
        if self._dialog is not None:
            self._dialog.raise_()
            self._dialog.activateWindow()
            return
        from .gui.installer_dialog import InstallerDialog
        self._dialog = InstallerDialog(self.iface.mainWindow())
        self._dialog.finished.connect(lambda _: setattr(self, "_dialog", None))
        self._dialog.show()
