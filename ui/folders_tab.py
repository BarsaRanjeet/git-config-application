"""Tab for associating folders with profiles."""
from __future__ import annotations

from pathlib import Path
from typing import List

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from models import FolderMapping, SSHKey
from services import GitService, SSHService, StorageService

from .dialogs import ChangeRemoteDialog, FolderMappingDialog


class FoldersTab(QWidget):
    """Manages folder-to-profile mappings and shows the active profile."""

    mappings_changed = Signal()

    def __init__(
        self,
        storage: StorageService,
        git_service: GitService,
        ssh_service: SSHService,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._storage = storage
        self._git = git_service
        self._ssh = ssh_service

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Folder", "Profile"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)

        add_btn = QPushButton("Add mapping…")
        add_btn.clicked.connect(self._add)
        edit_btn = QPushButton("Edit…")
        edit_btn.clicked.connect(self._edit)
        del_btn = QPushButton("Remove")
        del_btn.clicked.connect(self._delete)

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(add_btn)
        row.addWidget(edit_btn)
        row.addWidget(del_btn)

        self._active_label = QLabel()
        self._active_label.setWordWrap(True)
        self._active_label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        detect_btn = QPushButton("Detect active profile for current repo…")
        detect_btn.clicked.connect(self._detect_active)
        change_btn = QPushButton("Change git remote URL…")
        change_btn.clicked.connect(self._change_remote)

        detect_row = QHBoxLayout()
        detect_row.addWidget(detect_btn)
        detect_row.addWidget(change_btn)
        detect_row.addStretch(1)

        layout = QVBoxLayout(self)
        layout.addWidget(self.table)
        layout.addLayout(row)
        layout.addSpacing(8)
        layout.addWidget(QLabel("Active profile detection:"))
        layout.addWidget(self._active_label)
        layout.addLayout(detect_row)

        self.refresh()

    # ---- Public API ---------------------------------------------------

    def refresh(self) -> None:
        mappings = self._storage.mappings
        self.table.setRowCount(len(mappings))
        for row, mapping in enumerate(mappings):
            self._set(row, 0, mapping.folder_path)
            self._set(row, 1, mapping.profile_name)
        self._active_label.setText("(not detected)")
        self.mappings_changed.emit()

    # ---- Helpers ------------------------------------------------------

    def _set(self, row: int, col: int, text: str) -> None:
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() ^ Qt.ItemIsEditable)
        self.table.setItem(row, col, item)

    def _selected(self) -> FolderMapping | None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._storage.mappings):
            return None
        return self._storage.mappings[row]

    def _profiles(self) -> List:
        return self._storage.profiles

    # ---- Actions ------------------------------------------------------

    def _add(self) -> None:
        if not self._profiles():
            QMessageBox.warning(self, "No profiles", "Create a profile first.")
            return
        dlg = FolderMappingDialog(self._profiles(), parent=self)
        if not dlg.exec():
            return
        self._storage.add_mapping(FolderMapping(dlg.folder, dlg.profile_name))
        self.refresh()

    def _edit(self) -> None:
        mapping = self._selected()
        if mapping is None:
            QMessageBox.information(self, "No selection", "Select a mapping first.")
            return
        dlg = FolderMappingDialog(
            self._profiles(),
            folder=mapping.folder_path,
            profile_name=mapping.profile_name,
            parent=self,
        )
        if not dlg.exec():
            return
        # replace: delete old, add new
        self._storage.delete_mapping(mapping.folder_path)
        self._storage.add_mapping(FolderMapping(dlg.folder, dlg.profile_name))
        self.refresh()

    def _delete(self) -> None:
        mapping = self._selected()
        if mapping is None:
            return
        self._storage.delete_mapping(mapping.folder_path)
        self.refresh()

    def _pick_repo(self) -> Path | None:
        from PySide6.QtWidgets import QFileDialog

        path = QFileDialog.getExistingDirectory(
            self, "Select repository folder", str(Path.cwd())
        )
        if not path:
            return None
        repo_root = self._git.detect_repo_root(Path(path))
        if repo_root is None:
            QMessageBox.warning(self, "Not a Git repo", "No Git repository found there.")
            return None
        return repo_root

    def _detect_active(self) -> None:
        repo = self._pick_repo()
        if repo is None:
            return
        profile = self._git.active_profile_for_path(
            repo, self._storage.mappings, self._storage.profiles
        )
        user_name, user_email = self._git.get_effective_identity(repo)
        lines = [f"Repository: {repo}"]
        if profile:
            lines.append(
                f"Mapped profile: {profile.name} "
                f"<{profile.user_email}>"
            )
        else:
            lines.append("Mapped profile: (none — no folder mapping matches)")
        lines.append(
            f"Effective git identity: {user_name or '(unset)'} <{user_email or '(unset)'}>"
        )
        self._active_label.setText("\n".join(lines))

    def _change_remote(self) -> None:
        """Pick a repo + remote + profile and rewrite the remote URL.

        Works for SCP-style, ``ssh://`` and ``https(s)://`` URLs. If the
        repo falls under a folder mapping the mapped profile is preselected;
        otherwise the user can pick any profile that has an SSH key.
        Before writing, ``~/.ssh/config`` is regenerated so the alias exists.
        """
        from PySide6.QtWidgets import QInputDialog

        repo = self._pick_repo()
        if repo is None:
            return

        remotes = self._git.list_remotes(repo)
        if not remotes:
            QMessageBox.warning(
                self, "No remotes",
                "This repository has no configured remotes.",
            )
            return

        if len(remotes) == 1:
            remote_name = remotes[0]
        else:
            remote_name, ok = QInputDialog.getItem(
                self, "Select remote", "Remote:", remotes, 0, False
            )
            if not ok:
                return

        current_url = self._git.get_remote_url(repo, remote_name) or ""

        usable_profiles = [
            p for p in self._storage.profiles if p.ssh_key_path
        ]
        if not usable_profiles:
            QMessageBox.warning(
                self, "No profiles",
                "Create a profile with an SSH key attached first.",
            )
            return

        default_profile = self._git.active_profile_for_path(
            repo, self._storage.mappings, self._storage.profiles
        )
        if default_profile is not None and not default_profile.ssh_key_path:
            default_profile = None

        dlg = ChangeRemoteDialog(
            repo_path=repo,
            remote_name=remote_name,
            current_url=current_url,
            profiles=usable_profiles,
            git_service=self._git,
            default_profile=default_profile,
            parent=self,
        )
        if not dlg.exec():
            return

        profile = dlg.selected_profile()
        new_url = dlg.new_url()
        if new_url is None:
            QMessageBox.information(
                self, "Nothing to do",
                f"Remote URL '{current_url}' cannot be rewritten (unknown format).",
            )
            return
        if new_url == current_url:
            QMessageBox.information(
                self, "Up to date", "Remote already uses this alias.",
            )
            return

        # Ensure ~/.ssh/config contains the host alias for the chosen key
        # *before* we point Git at it, otherwise fetch/push will fail with
        # "Could not resolve hostname <alias>".
        try:
            key = SSHKey.from_private_path(Path(profile.ssh_key_path))
            existing = {
                SSHKey.from_private_path(Path(p.ssh_key_path))
                for p in self._storage.profiles if p.ssh_key_path
            }
            existing.add(key)
            self._ssh.write_host_aliases(existing)
        except Exception as exc:  # noqa: BLE001 - surface any ssh-config error
            QMessageBox.critical(self, "SSH config failed", str(exc))
            return

        try:
            self._git.set_remote_url(repo, new_url, remote_name)
        except Exception as exc:  # noqa: BLE001 - surface any git error
            QMessageBox.critical(self, "git failed", str(exc))
            return

        QMessageBox.information(
            self, "Remote updated",
            f"{remote_name} set to\n  {new_url}\n\n"
            f"~/.ssh/config updated with Host {key.host_alias}.",
        )
