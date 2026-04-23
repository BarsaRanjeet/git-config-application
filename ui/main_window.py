"""Top-level application window."""
from __future__ import annotations

from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QMainWindow,
    QMessageBox,
    QStatusBar,
    QTabWidget,
)

from services import GitService, SSHService, StorageService

from .folders_tab import FoldersTab
from .keys_tab import KeysTab
from .profiles_tab import ProfilesTab


class MainWindow(QMainWindow):
    """Main window hosting the Keys / Profiles / Folder Mapping tabs."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Git Config Application")
        self.resize(900, 560)

        self._storage = StorageService()
        self._ssh = SSHService()
        self._git = GitService()

        self.keys_tab = KeysTab(self._ssh)
        self.profiles_tab = ProfilesTab(self._storage, self.keys_tab.keys)
        self.folders_tab = FoldersTab(self._storage, self._git, self._ssh)

        tabs = QTabWidget()
        tabs.addTab(self.keys_tab, "Keys")
        tabs.addTab(self.profiles_tab, "Profiles")
        tabs.addTab(self.folders_tab, "Folder Mapping")
        self.setCentralWidget(tabs)

        self.setStatusBar(QStatusBar(self))

        self._build_menu()

        # Keep profile dialog's key list fresh.
        self.keys_tab.keys_changed.connect(self.profiles_tab.refresh)

    # ---- Menu ---------------------------------------------------------

    def _build_menu(self) -> None:
        menu = self.menuBar().addMenu("&File")

        apply_action = QAction("&Apply configuration", self)
        apply_action.setShortcut("Ctrl+S")
        apply_action.triggered.connect(self._apply_configuration)
        menu.addAction(apply_action)

        reload_action = QAction("&Reload", self)
        reload_action.setShortcut("F5")
        reload_action.triggered.connect(self._reload)
        menu.addAction(reload_action)

        menu.addSeparator()

        quit_action = QAction("&Quit", self)
        quit_action.setShortcut("Ctrl+Q")
        quit_action.triggered.connect(self.close)
        menu.addAction(quit_action)

        help_menu = self.menuBar().addMenu("&Help")
        about = QAction("&About", self)
        about.triggered.connect(self._about)
        help_menu.addAction(about)

    # ---- Actions ------------------------------------------------------

    def _reload(self) -> None:
        self._storage.load()
        self.keys_tab.refresh()
        self.profiles_tab.refresh()
        self.folders_tab.refresh()
        self.statusBar().showMessage("Reloaded.", 3000)

    def _apply_configuration(self) -> None:
        """Write per-profile gitconfig, ~/.gitconfig includes, and ~/.ssh/config."""
        from pathlib import Path

        from models import SSHKey

        try:
            for profile in self._storage.profiles:
                self._git.write_profile_config(profile)

            self._git.write_includes(
                self._storage.mappings, self._storage.profiles
            )

            # Build SSH host aliases from keys referenced by any profile.
            referenced_paths = {
                p.ssh_key_path for p in self._storage.profiles if p.ssh_key_path
            }
            keys = [
                SSHKey.from_private_path(Path(p)) for p in referenced_paths
            ]
            self._ssh.write_host_aliases(keys)
        except Exception as exc:  # noqa: BLE001 - show to user
            QMessageBox.critical(self, "Apply failed", str(exc))
            return

        QMessageBox.information(
            self,
            "Configuration applied",
            "Wrote ~/.gitconfig, ~/.gitconfig-<profile> files, and ~/.ssh/config.",
        )
        self.statusBar().showMessage("Configuration applied.", 5000)

    def _about(self) -> None:
        QMessageBox.about(
            self,
            "About Git Config Application",
            (
                "Git Config Application\n"
                "Manage multiple Git identities, SSH keys and\n"
                "folder-based Git configuration using includeIf."
            ),
        )
