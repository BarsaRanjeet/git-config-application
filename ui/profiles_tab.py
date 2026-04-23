"""Tab for viewing and managing Git identity profiles."""
from __future__ import annotations

from typing import Callable, List

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from models import Profile, SSHKey
from services import StorageService

from .dialogs import ProfileDialog


class ProfilesTab(QWidget):
    """Edit the list of Git profiles stored in ``~/.git_profiles.json``."""

    profiles_changed = Signal()

    def __init__(
        self,
        storage: StorageService,
        keys_provider: Callable[[], List[SSHKey]],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._storage = storage
        self._keys_provider = keys_provider

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Profile", "user.name", "user.email", "SSH key"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)

        add_btn = QPushButton("Add…")
        add_btn.clicked.connect(self._add_profile)
        edit_btn = QPushButton("Edit…")
        edit_btn.clicked.connect(self._edit_profile)
        del_btn = QPushButton("Delete")
        del_btn.clicked.connect(self._delete_profile)

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(add_btn)
        row.addWidget(edit_btn)
        row.addWidget(del_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(self.table)
        layout.addLayout(row)

        self.refresh()

    # ---- Public API ---------------------------------------------------

    def refresh(self) -> None:
        profiles = self._storage.profiles
        self.table.setRowCount(len(profiles))
        for row, profile in enumerate(profiles):
            self._set(row, 0, profile.name)
            self._set(row, 1, profile.user_name)
            self._set(row, 2, profile.user_email)
            self._set(
                row, 3,
                profile.ssh_key_path.rsplit("/", 1)[-1] if profile.ssh_key_path else "(none)",
            )
        self.profiles_changed.emit()

    # ---- Internal helpers --------------------------------------------

    def _set(self, row: int, col: int, text: str) -> None:
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() ^ Qt.ItemIsEditable)
        self.table.setItem(row, col, item)

    def _selected_profile(self) -> Profile | None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._storage.profiles):
            return None
        return self._storage.profiles[row]

    def _add_profile(self) -> None:
        dlg = ProfileDialog(self._keys_provider(), parent=self)
        if not dlg.exec():
            return
        try:
            self._storage.add_profile(dlg.profile())
        except ValueError as exc:
            QMessageBox.warning(self, "Duplicate", str(exc))
            return
        self.refresh()

    def _edit_profile(self) -> None:
        profile = self._selected_profile()
        if profile is None:
            QMessageBox.information(self, "No selection", "Select a profile first.")
            return
        dlg = ProfileDialog(self._keys_provider(), profile=profile, parent=self)
        if not dlg.exec():
            return
        try:
            self._storage.update_profile(profile.name, dlg.profile())
        except (KeyError, ValueError) as exc:
            QMessageBox.critical(self, "Update failed", str(exc))
            return
        self.refresh()

    def _delete_profile(self) -> None:
        profile = self._selected_profile()
        if profile is None:
            return
        confirm = QMessageBox.question(
            self, "Delete profile",
            f"Delete profile '{profile.name}'? Associated folder mappings will also be removed.",
        )
        if confirm != QMessageBox.Yes:
            return
        self._storage.delete_profile(profile.name)
        self.refresh()
