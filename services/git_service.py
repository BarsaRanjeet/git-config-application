"""Generation of Git configuration files and helpers for repo inspection."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from models import FolderMapping, Profile, SSHKey

GITCONFIG_PATH = Path.home() / ".gitconfig"

GIT_BEGIN_MARKER = "# >>> git-config-application >>>"
GIT_END_MARKER = "# <<< git-config-application <<<"


class GitService:
    """Writes profile-specific git configs and manages ~/.gitconfig includes."""

    # ---- Per-profile gitconfig files ---------------------------------

    def write_profile_config(self, profile: Profile) -> Path:
        """Write ``~/.gitconfig-{profile}`` with the ``[user]`` block."""
        target = profile.gitconfig_path
        lines = [
            "# Managed by git-config-application.",
            "# This file is sourced from ~/.gitconfig via includeIf.",
            "[user]",
            f"    name = {profile.user_name}",
            f"    email = {profile.user_email}",
        ]
        target.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return target

    def delete_profile_config(self, profile_name: str) -> None:
        target = Path.home() / f".gitconfig-{profile_name}"
        if target.exists():
            target.unlink()

    # ---- Main ~/.gitconfig block -------------------------------------

    def write_includes(
        self,
        mappings: Iterable[FolderMapping],
        profiles: Iterable[Profile],
    ) -> None:
        """Rewrite the ``includeIf`` block managed by this app in ~/.gitconfig."""
        profile_by_name = {p.name: p for p in profiles}

        managed_lines: list[str] = [GIT_BEGIN_MARKER]
        for mapping in mappings:
            profile = profile_by_name.get(mapping.profile_name)
            if profile is None:
                continue
            # ensure per-profile file exists
            if not profile.gitconfig_path.exists():
                self.write_profile_config(profile)

            managed_lines.extend([
                "",
                f'[includeIf "gitdir:{mapping.gitdir_pattern()}"]',
                f"    path = {profile.gitconfig_path}",
            ])
        managed_lines.extend(["", GIT_END_MARKER, ""])
        managed_block = "\n".join(managed_lines)

        existing = GITCONFIG_PATH.read_text(encoding="utf-8") if GITCONFIG_PATH.exists() else ""
        new_content = self._replace_block(existing, managed_block)
        if not new_content.endswith("\n"):
            new_content += "\n"
        GITCONFIG_PATH.write_text(new_content, encoding="utf-8")

    @staticmethod
    def _replace_block(existing: str, managed_block: str) -> str:
        pattern = re.compile(
            re.escape(GIT_BEGIN_MARKER) + r".*?" + re.escape(GIT_END_MARKER) + r"\n?",
            re.DOTALL,
        )
        if pattern.search(existing):
            return pattern.sub(managed_block, existing)
        if existing and not existing.endswith("\n"):
            existing += "\n"
        if existing:
            existing += "\n"
        return existing + managed_block

    # ---- Repo inspection helpers -------------------------------------

    @staticmethod
    def detect_repo_root(path: Path) -> Optional[Path]:
        path = Path(path).expanduser()
        try:
            result = subprocess.run(
                ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
                capture_output=True, text=True, check=False,
            )
        except FileNotFoundError:
            return None
        if result.returncode != 0:
            return None
        return Path(result.stdout.strip())

    @staticmethod
    def get_remote_url(repo_path: Path, remote: str = "origin") -> Optional[str]:
        result = subprocess.run(
            ["git", "-C", str(repo_path), "remote", "get-url", remote],
            capture_output=True, text=True, check=False,
        )
        if result.returncode != 0:
            return None
        return result.stdout.strip() or None

    @staticmethod
    def set_remote_url(repo_path: Path, url: str, remote: str = "origin") -> None:
        subprocess.run(
            ["git", "-C", str(repo_path), "remote", "set-url", remote, url],
            capture_output=True, text=True, check=True,
        )

    @staticmethod
    def list_remotes(repo_path: Path) -> List[str]:
        result = subprocess.run(
            ["git", "-C", str(repo_path), "remote"],
            capture_output=True, text=True, check=False,
        )
        if result.returncode != 0:
            return []
        return [line.strip() for line in result.stdout.splitlines() if line.strip()]

    @staticmethod
    def get_effective_identity(repo_path: Path) -> Tuple[Optional[str], Optional[str]]:
        def read(key: str) -> Optional[str]:
            r = subprocess.run(
                ["git", "-C", str(repo_path), "config", "--get", key],
                capture_output=True, text=True, check=False,
            )
            if r.returncode != 0:
                return None
            return r.stdout.strip() or None
        return read("user.name"), read("user.email")

    @classmethod
    def active_profile_for_path(
        cls,
        path: Path,
        mappings: List[FolderMapping],
        profiles: List[Profile],
    ) -> Optional[Profile]:
        """Pick the profile whose mapping is the deepest prefix of ``path``."""
        path = Path(path).expanduser().resolve()
        best: Optional[FolderMapping] = None
        best_len = -1
        for mapping in mappings:
            try:
                mapping_root = mapping.path.resolve()
            except OSError:
                continue
            try:
                path.relative_to(mapping_root)
            except ValueError:
                continue
            if len(str(mapping_root)) > best_len:
                best = mapping
                best_len = len(str(mapping_root))
        if best is None:
            return None
        return next((p for p in profiles if p.name == best.profile_name), None)

    # ---- Remote URL rewriting ----------------------------------------

    _SCP_RE = re.compile(
        r"^(?P<user>[^@]+)@(?P<host>[^:]+):(?P<path>.+)$"
    )
    _SSH_RE = re.compile(
        r"^ssh://(?P<user>[^@]+)@(?P<host>[^:/]+)(?::(?P<port>\d+))?/(?P<path>.+)$"
    )
    _HTTPS_RE = re.compile(
        r"^https?://(?:(?P<user>[^@/]+)@)?(?P<host>[^:/]+)(?::\d+)?/(?P<path>.+?)/?$"
    )

    @classmethod
    def rewrite_remote_for_key(cls, url: str, key: SSHKey) -> Optional[str]:
        """Rewrite a remote URL so it uses the given key's SSH host alias.

        Supports SCP-style (``git@host:path``), ``ssh://``, and ``https://`` /
        ``http://`` URLs. HTTPS URLs are converted into SCP-style SSH form
        using ``git`` as the user. Returns ``None`` if the URL format is not
        recognised.
        """
        m = cls._SCP_RE.match(url)
        if m:
            user = m.group("user")
            path = m.group("path")
            return f"{user}@{key.host_alias}:{path}"

        m = cls._SSH_RE.match(url)
        if m:
            user = m.group("user")
            port = m.group("port")
            path = m.group("path")
            port_part = f":{port}" if port else ""
            return f"ssh://{user}@{key.host_alias}{port_part}/{path}"

        m = cls._HTTPS_RE.match(url)
        if m:
            path = m.group("path")
            # HTTPS URLs have no user; default to git for GitHub/GitLab-style hosts.
            return f"git@{key.host_alias}:{path}"

        return None
