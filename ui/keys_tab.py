"""Tab for viewing and managing SSH keys."""
from __future__ import annotations

from pathlib import Path
from typing import List

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from models import SSHKey
from services import SSHService

from .dialogs import GenerateKeyDialog, PublicKeyDialog


class KeysTab(QWidget):
    """Lists SSH keys found in ~/.ssh/ and exposes basic operations."""

    keys_changed = Signal()

    def __init__(self, ssh_service: SSHService, parent=None) -> None:
        super().__init__(parent)
        self._ssh = ssh_service
        self._keys: List[SSHKey] = []

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Name", "Private key", "Public key", "Host alias"]
        )
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self.refresh)
        view_btn = QPushButton("View public key")
        view_btn.clicked.connect(self._view_public)
        copy_btn = QPushButton("Copy public key")
        copy_btn.clicked.connect(self._copy_public)
        add_btn = QPushButton("Add existing…")
        add_btn.clicked.connect(self._import_key)
        gen_btn = QPushButton("Generate new…")
        gen_btn.clicked.connect(self._generate_key)

        btn_row = QHBoxLayout()
        btn_row.addWidget(refresh_btn)
        btn_row.addWidget(view_btn)
        btn_row.addWidget(copy_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(add_btn)
        btn_row.addWidget(gen_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(self.table)
        layout.addLayout(btn_row)

        self.refresh()

    # ---- Public API ---------------------------------------------------

    def keys(self) -> List[SSHKey]:
        return list(self._keys)

    def refresh(self) -> None:
        self._keys = self._ssh.list_keys()
        self.table.setRowCount(len(self._keys))
        for row, key in enumerate(self._keys):
            self._set_cell(row, 0, key.name)
            self._set_cell(row, 1, str(key.private_path))
            self._set_cell(
                row, 2, str(key.public_path) if key.has_public else "(missing)"
            )
            self._set_cell(row, 3, key.host_alias)
        self.keys_changed.emit()

    # ---- Internal helpers --------------------------------------------

    def _set_cell(self, row: int, col: int, text: str) -> None:
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() ^ Qt.ItemIsEditable)
        self.table.setItem(row, col, item)

    def _selected_key(self) -> SSHKey | None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._keys):
            return None
        return self._keys[row]

    def _view_public(self) -> None:
        key = self._selected_key()
        if key is None:
            QMessageBox.information(self, "No selection", "Select a key first.")
            return
        if not key.has_public:
            QMessageBox.warning(
                self, "No public key",
                f"No .pub file exists for {key.name}.",
            )
            return
        dlg = PublicKeyDialog(f"Public key — {key.name}", key.read_public_key(), self)
        dlg.exec()

    def _copy_public(self) -> None:
        from PySide6.QtGui import QGuiApplication

        key = self._selected_key()
        if key is None:
            QMessageBox.information(self, "No selection", "Select a key first.")
            return
        if not key.has_public:
            QMessageBox.warning(self, "No public key", f"No .pub file for {key.name}.")
            return
        QGuiApplication.clipboard().setText(key.read_public_key())
        QMessageBox.information(self, "Copied", "Public key copied to clipboard.")

    def _import_key(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Select private key", str(Path.home() / ".ssh")
        )
        if not path:
            return
        try:
            self._ssh.import_key(Path(path))
        except (FileExistsError, FileNotFoundError, OSError, ValueError) as exc:
            QMessageBox.critical(self, "Import failed", str(exc))
            return
        self.refresh()

    def _generate_key(self) -> None:
        dlg = GenerateKeyDialog(self)
        if not dlg.exec():
            return
        try:
            self._ssh.generate_key(
                key_name=dlg.key_name,
                comment=dlg.comment,
                key_type=dlg.key_type,
                passphrase=dlg.passphrase,
            )
        except (FileExistsError, ValueError, RuntimeError, OSError) as exc:
            QMessageBox.critical(self, "Generation failed", str(exc))
            return
        self.refresh()
