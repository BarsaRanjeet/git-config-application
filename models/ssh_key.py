"""Data model describing an SSH key pair on disk."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class SSHKey:
    """Represents a detected SSH key on disk.

    Only file paths are held in memory; the key material itself is read
    lazily on demand so the application never stores private keys.
    """

    name: str
    private_path: Path
    public_path: Optional[Path] = None

    @property
    def has_public(self) -> bool:
        return self.public_path is not None and self.public_path.exists()

    @property
    def host_alias(self) -> str:
        """Derive a stable SSH host alias from the key name."""
        return f"github-{self.name}"

    def read_public_key(self) -> str:
        if not self.has_public:
            raise FileNotFoundError(f"No public key available for {self.name}")
        assert self.public_path is not None
        return self.public_path.read_text(encoding="utf-8").strip()

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "private_path": str(self.private_path),
            "public_path": str(self.public_path) if self.public_path else None,
        }

    @classmethod
    def from_private_path(cls, private_path: Path) -> "SSHKey":
        private_path = Path(private_path).expanduser()
        pub = private_path.with_suffix(private_path.suffix + ".pub") \
            if private_path.suffix else private_path.with_name(private_path.name + ".pub")
        return cls(
            name=private_path.name,
            private_path=private_path,
            public_path=pub if pub.exists() else None,
        )
