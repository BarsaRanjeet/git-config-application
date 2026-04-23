"""Reusable dialog windows."""
from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QVBoxLayout,
)

from models import Profile


class ProfileDialog(QDialog):
    """Add/Edit a :class:`Profile`."""

    def __init__(
        self,
        keys: List[SSHKey],
        profile: Optional[Profile] = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Edit Profile" if profile else "New Profile")
        self.setMinimumWidth(380)

        self._name = QLineEdit(profile.name if profile else "")
        self._user_name = QLineEdit(profile.user_name if profile else "")
        self._user_email = QLineEdit(profile.user_email if profile else "")
        self._key_combo = QComboBox()
        self._key_combo.addItem("— none —", None)
        for key in keys:
            self._key_combo.addItem(key.name, str(key.private_path))
        if profile and profile.ssh_key_path:
            idx = self._key_combo.findData(profile.ssh_key_path)
            if idx >= 0:
                self._key_combo.setCurrentIndex(idx)

        form = QFormLayout()
        form.addRow("Profile name:", self._name)
        form.addRow("Git user.name:", self._user_name)
        form.addRow("Git user.email:", self._user_email)
        form.addRow("SSH key:", self._key_combo)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, parent=self
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def _on_accept(self) -> None:
        if not self._name.text().strip():
            QMessageBox.warning(self, "Missing data", "Profile name is required.")
            return
        if not self._user_name.text().strip() or not self._user_email.text().strip():
            QMessageBox.warning(
                self, "Missing data", "user.name and user.email are required."
            )
            return
        self.accept()

    def profile(self) -> Profile:
        return Profile(
            name=self._name.text().strip(),
            user_name=self._user_name.text().strip(),
            user_email=self._user_email.text().strip(),
            ssh_key_path=self._key_combo.currentData(),
        )


class GenerateKeyDialog(QDialog):
    """Collect parameters for ``ssh-keygen``."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Generate SSH key")
        self.setMinimumWidth(360)

        self._name = QLineEdit("id_ed25519_new")
        self._comment = QLineEdit("")
        self._comment.setPlaceholderText("email or description (optional)")
        self._type = QComboBox()
        self._type.addItems(["ed25519", "rsa", "ecdsa"])
        self._passphrase = QLineEdit("")
        self._passphrase.setEchoMode(QLineEdit.Password)
        self._passphrase.setPlaceholderText("empty for no passphrase")

        form = QFormLayout()
        form.addRow("File name:", self._name)
        form.addRow("Comment:", self._comment)
        form.addRow("Type:", self._type)
        form.addRow("Passphrase:", self._passphrase)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, parent=self
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    @property
    def key_name(self) -> str:
        return self._name.text().strip()

    @property
    def comment(self) -> str:
        return self._comment.text().strip()

    @property
    def key_type(self) -> str:
        return self._type.currentText()

    @property
    def passphrase(self) -> str:
        return self._passphrase.text()


class PublicKeyDialog(QDialog):
    """Read-only view of a public key with a copy-to-clipboard button."""

    def __init__(self, title: str, content: str, parent=None) -> None:
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtWidgets import QPushButton

        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(560, 220)

        self._text = QPlainTextEdit(content)
        self._text.setReadOnly(True)

        copy_btn = QPushButton("Copy to clipboard")
        def _copy() -> None:
            QGuiApplication.clipboard().setText(content)
        copy_btn.clicked.connect(_copy)

        close = QDialogButtonBox(QDialogButtonBox.Close, parent=self)
        close.rejected.connect(self.reject)
        close.accepted.connect(self.accept)

        layout = QVBoxLayout(self)
        layout.addWidget(self._text)
        layout.addWidget(copy_btn)
        layout.addWidget(close)


class FolderMappingDialog(QDialog):
    """Pick a folder and a profile to associate with it."""

    def __init__(
        self,
        profiles: List[Profile],
        folder: str = "",
        profile_name: Optional[str] = None,
        parent=None,
    ) -> None:
        from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QPushButton

        super().__init__(parent)
        self.setWindowTitle("Folder mapping")
        self.setMinimumWidth(480)

        self._folder = QLineEdit(folder)
        browse = QPushButton("Browse…")
        def _browse() -> None:
            chosen = QFileDialog.getExistingDirectory(
                self, "Select folder", self._folder.text() or str(_home())
            )
            if chosen:
                self._folder.setText(chosen)
        browse.clicked.connect(_browse)

        row = QHBoxLayout()
        row.addWidget(self._folder)
        row.addWidget(browse)

        self._profile = QComboBox()
        for p in profiles:
            self._profile.addItem(p.name)
        if profile_name:
            idx = self._profile.findText(profile_name)
            if idx >= 0:
                self._profile.setCurrentIndex(idx)

        form = QFormLayout()
        form.addRow("Folder:", row)
        form.addRow("Profile:", self._profile)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, parent=self
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def _on_accept(self) -> None:
        if not self._folder.text().strip():
            QMessageBox.warning(self, "Missing data", "Pick a folder.")
            return
        if self._profile.count() == 0:
            QMessageBox.warning(self, "No profiles", "Create a profile first.")
            return
        self.accept()

    @property
    def folder(self) -> str:
        return self._folder.text().strip()

    @property
    def profile_name(self) -> str:
        return self._profile.currentText()


def _home():
    from pathlib import Path
    return Path.home()


class ChangeRemoteDialog(QDialog):
    """Pick a profile for a repo and preview the rewritten remote URL."""

    def __init__(
        self,
        repo_path,
        remote_name: str,
        current_url: str,
        profiles: List[Profile],
        git_service,
        default_profile: Optional[Profile] = None,
        parent=None,
    ) -> None:
        from pathlib import Path as _Path

        from PySide6.QtWidgets import QLabel

        from models import SSHKey

        super().__init__(parent)
        self.setWindowTitle("Change git remote URL")
        self.setMinimumWidth(540)

        self._git = git_service
        self._current_url = current_url

        self._repo_label = QLabel(str(repo_path))
        self._remote_label = QLabel(remote_name)
        self._current_label = QLabel(current_url or "(not set)")
        self._current_label.setTextInteractionFlags(Qt.TextSelectableByMouse)

        self._profile = QComboBox()
        usable: list[Profile] = []
        for p in profiles:
            if p.ssh_key_path:
                self._profile.addItem(f"{p.name}  —  {p.ssh_key_path}", p)
                usable.append(p)

        self._preview = QLabel("(choose a profile)")
        self._preview.setWordWrap(True)
        self._preview.setTextInteractionFlags(Qt.TextSelectableByMouse)

        def _update_preview() -> None:
            profile: Profile | None = self._profile.currentData()
            if profile is None or not profile.ssh_key_path:
                self._preview.setText("(no SSH key on selected profile)")
                return
            key = SSHKey.from_private_path(_Path(profile.ssh_key_path))
            rewritten = self._git.rewrite_remote_for_key(current_url, key) \
                if current_url else None
            if rewritten is None:
                self._preview.setText(
                    "Cannot rewrite this URL automatically (unknown format)."
                )
            elif rewritten == current_url:
                self._preview.setText("Remote already uses the correct alias.")
            else:
                self._preview.setText(rewritten)

        self._profile.currentIndexChanged.connect(_update_preview)

        if default_profile and default_profile in usable:
            self._profile.setCurrentIndex(usable.index(default_profile))
        _update_preview()

        form = QFormLayout()
        form.addRow("Repository:", self._repo_label)
        form.addRow("Remote:", self._remote_label)
        form.addRow("Current URL:", self._current_label)
        form.addRow("Profile:", self._profile)
        form.addRow("New URL:", self._preview)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, parent=self
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        self._ok = buttons.button(QDialogButtonBox.Ok)
        self._ok.setText("Update remote")

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def _on_accept(self) -> None:
        profile = self._profile.currentData()
        if profile is None:
            QMessageBox.warning(
                self, "No profile",
                "Select a profile with an SSH key attached.",
            )
            return
        self.accept()

    def selected_profile(self) -> Profile:
        return self._profile.currentData()

    def new_url(self) -> Optional[str]:
        from pathlib import Path as _Path

        from models import SSHKey

        profile: Profile = self._profile.currentData()
        if profile is None or not profile.ssh_key_path:
            return None
        key = SSHKey.from_private_path(_Path(profile.ssh_key_path))
        return self._git.rewrite_remote_for_key(self._current_url, key)
