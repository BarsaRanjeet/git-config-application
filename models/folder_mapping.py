"""Folder-to-profile mapping model."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class FolderMapping:
    """Associates a directory on disk with a named profile."""

    folder_path: str
    profile_name: str

    @property
    def path(self) -> Path:
        return Path(self.folder_path).expanduser()

    def gitdir_pattern(self) -> str:
        """Return the path pattern used in Git's ``includeIf gitdir`` directive.

        A trailing slash is required so the rule matches repositories
        anywhere underneath the mapped folder.
        """
        p = str(self.path.resolve())
        if not p.endswith("/"):
            p += "/"
        return p

    def to_dict(self) -> dict:
        return {"folder_path": self.folder_path, "profile_name": self.profile_name}

    @classmethod
    def from_dict(cls, data: dict) -> "FolderMapping":
        return cls(folder_path=data["folder_path"], profile_name=data["profile_name"])
