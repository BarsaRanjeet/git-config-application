"""Git identity profile model."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class Profile:
    """A named Git identity tied to an SSH key.

    ``ssh_key_path`` stores only the path to the private key file;
    the file contents are never held by the application.
    """

    name: str
    user_name: str
    user_email: str
    ssh_key_path: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "user_name": self.user_name,
            "user_email": self.user_email,
            "ssh_key_path": self.ssh_key_path,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Profile":
        return cls(
            name=data["name"],
            user_name=data.get("user_name", ""),
            user_email=data.get("user_email", ""),
            ssh_key_path=data.get("ssh_key_path"),
        )

    @property
    def gitconfig_path(self) -> Path:
        """Path to the profile-specific include file."""
        return Path.home() / f".gitconfig-{self.name}"
