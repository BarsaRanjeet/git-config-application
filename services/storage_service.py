"""Persistence for profiles and folder mappings in ~/.git_profiles.json."""
from __future__ import annotations

import json
from pathlib import Path
from typing import List

from models import FolderMapping, Profile

CONFIG_FILE = Path.home() / ".git_profiles.json"


class StorageService:
    """Reads and writes the application's JSON config file."""

    def __init__(self, config_path: Path = CONFIG_FILE) -> None:
        self.config_path = Path(config_path)
        self.profiles: List[Profile] = []
        self.mappings: List[FolderMapping] = []
        self.load()

    def load(self) -> None:
        if not self.config_path.exists():
            self.profiles = []
            self.mappings = []
            return
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            self.profiles = []
            self.mappings = []
            return

        # Legacy format: a bare list of profile dicts like
        # [{"name": "...", "email": "..."}]
        # Normalise it into the new {"profiles": [...], "mappings": []} shape
        # and re-save so subsequent loads hit the fast path.
        if isinstance(data, list):
            data = {
                "profiles": [self._migrate_legacy_profile(p) for p in data if isinstance(p, dict)],
                "mappings": [],
            }
            legacy_migrated = True
        elif isinstance(data, dict):
            legacy_migrated = False
        else:
            self.profiles = []
            self.mappings = []
            return

        self.profiles = [Profile.from_dict(p) for p in data.get("profiles", [])]
        self.mappings = [FolderMapping.from_dict(m) for m in data.get("mappings", [])]

        if legacy_migrated:
            self.save()

    @staticmethod
    def _migrate_legacy_profile(raw: dict) -> dict:
        """Map a legacy ``{"name", "email"}`` entry to the current profile shape."""
        if "user_name" in raw or "user_email" in raw:
            return raw
        legacy_name = raw.get("name", "")
        legacy_email = raw.get("email", "")
        # The legacy schema didn't distinguish profile-name from user.name;
        # use it for both so the profile remains usable after migration.
        return {
            "name": legacy_name or "default",
            "user_name": legacy_name,
            "user_email": legacy_email,
            "ssh_key_path": raw.get("ssh_key_path"),
        }

    def save(self) -> None:
        payload = {
            "profiles": [p.to_dict() for p in self.profiles],
            "mappings": [m.to_dict() for m in self.mappings],
        }
        self.config_path.write_text(
            json.dumps(payload, indent=2), encoding="utf-8"
        )

    # ---- Profile CRUD -------------------------------------------------

    def get_profile(self, name: str) -> Profile | None:
        return next((p for p in self.profiles if p.name == name), None)

    def add_profile(self, profile: Profile) -> None:
        if self.get_profile(profile.name) is not None:
            raise ValueError(f"Profile '{profile.name}' already exists")
        self.profiles.append(profile)
        self.save()

    def update_profile(self, original_name: str, profile: Profile) -> None:
        for idx, p in enumerate(self.profiles):
            if p.name == original_name:
                self.profiles[idx] = profile
                if original_name != profile.name:
                    for m in self.mappings:
                        if m.profile_name == original_name:
                            m.profile_name = profile.name
                self.save()
                return
        raise KeyError(f"Profile '{original_name}' not found")

    def delete_profile(self, name: str) -> None:
        self.profiles = [p for p in self.profiles if p.name != name]
        self.mappings = [m for m in self.mappings if m.profile_name != name]
        self.save()

    # ---- Mapping CRUD -------------------------------------------------

    def add_mapping(self, mapping: FolderMapping) -> None:
        for m in self.mappings:
            if m.folder_path == mapping.folder_path:
                m.profile_name = mapping.profile_name
                self.save()
                return
        self.mappings.append(mapping)
        self.save()

    def delete_mapping(self, folder_path: str) -> None:
        self.mappings = [m for m in self.mappings if m.folder_path != folder_path]
        self.save()
