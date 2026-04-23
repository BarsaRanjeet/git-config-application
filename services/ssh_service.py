"""SSH key discovery, generation, and ~/.ssh/config management."""
from __future__ import annotations

import os
import re
import shutil
import stat
import subprocess
from pathlib import Path
from typing import Iterable, List, Optional

from models import SSHKey

SSH_DIR = Path.home() / ".ssh"
SSH_CONFIG_PATH = SSH_DIR / "config"

# Markers delimit the block of SSH config managed by this app so other
# user-added entries are preserved across regenerations.
SSH_BEGIN_MARKER = "# >>> git-config-application >>>"
SSH_END_MARKER = "# <<< git-config-application <<<"

# File names we must never treat as private keys.
_EXCLUDED_FILES = {
    "config",
    "known_hosts",
    "known_hosts.old",
    "authorized_keys",
    "authorized_keys2",
    "environment",
    "rc",
}


class SSHService:
    """Helpers for SSH key discovery and configuration."""

    def __init__(self, ssh_dir: Path = SSH_DIR) -> None:
        self.ssh_dir = Path(ssh_dir)

    # ---- Key discovery ------------------------------------------------

    def list_keys(self) -> List[SSHKey]:
        if not self.ssh_dir.exists():
            return []

        keys: list[SSHKey] = []
        seen: set[Path] = set()
        for entry in sorted(self.ssh_dir.iterdir()):
            if not entry.is_file():
                continue
            if entry.suffix == ".pub":
                continue
            if entry.name in _EXCLUDED_FILES:
                continue
            if entry.name.startswith("."):
                continue

            # Heuristic: only accept id_* files OR files that look like
            # they have a matching .pub, otherwise fall back to reading
            # the header. This avoids picking up random files.
            pub = entry.with_suffix(entry.suffix + ".pub") if entry.suffix else \
                entry.with_name(entry.name + ".pub")
            looks_like_key = (
                entry.name.startswith("id_")
                or pub.exists()
                or self._looks_like_private_key(entry)
            )
            if not looks_like_key:
                continue

            if entry in seen:
                continue
            seen.add(entry)
            keys.append(SSHKey.from_private_path(entry))
        return keys

    @staticmethod
    def _looks_like_private_key(path: Path) -> bool:
        try:
            with path.open("r", encoding="utf-8", errors="ignore") as fh:
                head = fh.read(64)
        except OSError:
            return False
        return "PRIVATE KEY" in head

    # ---- Key import / generation -------------------------------------

    def import_key(self, source_private: Path) -> SSHKey:
        """Copy an existing private (and its .pub) key into ~/.ssh/."""
        source_private = Path(source_private).expanduser().resolve()
        if not source_private.is_file():
            raise FileNotFoundError(source_private)

        self.ssh_dir.mkdir(mode=0o700, exist_ok=True)
        dest_private = self.ssh_dir / source_private.name

        if dest_private.resolve() == source_private:
            # Already inside ~/.ssh/, nothing to copy.
            return SSHKey.from_private_path(dest_private)

        if dest_private.exists():
            raise FileExistsError(f"{dest_private} already exists")

        shutil.copy2(source_private, dest_private)
        os.chmod(dest_private, stat.S_IRUSR | stat.S_IWUSR)

        source_public = source_private.with_suffix(source_private.suffix + ".pub") \
            if source_private.suffix else source_private.with_name(source_private.name + ".pub")
        if source_public.exists():
            dest_public = self.ssh_dir / source_public.name
            if not dest_public.exists():
                shutil.copy2(source_public, dest_public)
                os.chmod(dest_public, stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH)

        return SSHKey.from_private_path(dest_private)

    def generate_key(
        self,
        key_name: str,
        comment: str = "",
        key_type: str = "ed25519",
        passphrase: str = "",
    ) -> SSHKey:
        """Run ``ssh-keygen`` to create a new key pair in ~/.ssh/."""
        if not key_name or "/" in key_name or key_name.startswith("."):
            raise ValueError("Invalid key name")

        self.ssh_dir.mkdir(mode=0o700, exist_ok=True)
        target = self.ssh_dir / key_name
        if target.exists():
            raise FileExistsError(f"{target} already exists")

        cmd = [
            "ssh-keygen",
            "-t", key_type,
            "-f", str(target),
            "-N", passphrase,
            "-C", comment or key_name,
        ]
        result = subprocess.run(
            cmd, capture_output=True, text=True, check=False
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"ssh-keygen failed: {result.stderr.strip() or result.stdout.strip()}"
            )
        return SSHKey.from_private_path(target)

    # ---- SSH config management ---------------------------------------

    def read_ssh_config(self) -> str:
        if not SSH_CONFIG_PATH.exists():
            return ""
        return SSH_CONFIG_PATH.read_text(encoding="utf-8")

    def write_host_aliases(self, keys: Iterable[SSHKey], host: str = "github.com") -> None:
        """Write (or update) ``Host github-*`` blocks for each supplied key.

        Existing user-authored SSH config is preserved: only the block
        between the app markers is rewritten.
        """
        SSH_DIR.mkdir(mode=0o700, exist_ok=True)

        managed_block_lines: list[str] = [SSH_BEGIN_MARKER]
        for key in keys:
            managed_block_lines.extend([
                "",
                f"Host {key.host_alias}",
                f"    HostName {host}",
                "    User git",
                f"    IdentityFile {key.private_path}",
                "    IdentitiesOnly yes",
            ])
        managed_block_lines.extend(["", SSH_END_MARKER, ""])
        managed_block = "\n".join(managed_block_lines)

        existing = self.read_ssh_config()
        new_content = self._replace_block(existing, managed_block)

        # Ensure file ends with newline and correct perms.
        if not new_content.endswith("\n"):
            new_content += "\n"
        SSH_CONFIG_PATH.write_text(new_content, encoding="utf-8")
        os.chmod(SSH_CONFIG_PATH, stat.S_IRUSR | stat.S_IWUSR)

    @staticmethod
    def _replace_block(existing: str, managed_block: str) -> str:
        pattern = re.compile(
            re.escape(SSH_BEGIN_MARKER) + r".*?" + re.escape(SSH_END_MARKER) + r"\n?",
            re.DOTALL,
        )
        if pattern.search(existing):
            return pattern.sub(managed_block, existing)
        if existing and not existing.endswith("\n"):
            existing += "\n"
        if existing:
            existing += "\n"
        return existing + managed_block

    # ---- Utility helpers ---------------------------------------------

    @staticmethod
    def read_public_key(key: SSHKey) -> Optional[str]:
        if not key.has_public:
            return None
        return key.read_public_key()
