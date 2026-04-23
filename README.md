# Git Config Application

A cross-platform desktop app (PySide6) for managing multiple Git identities
and SSH keys per project folder. It generates `~/.gitconfig` include rules,
per-profile `~/.gitconfig-<name>` files, and host aliases in `~/.ssh/config`
so the right identity and SSH key are used automatically based on the folder
a repository lives in.

## Features

- **Keys tab** — Scans `~/.ssh/` for private keys (ignoring `*.pub`), lets you
  view/copy a public key, import an existing key, or generate a new one with
  `ssh-keygen`.
- **Profiles tab** — Create named Git identities (`user.name`, `user.email`)
  and attach an SSH key to each one.
- **Folder Mapping tab** — Map folders on disk to a profile. Also detects the
  active profile for the current repo and can rewrite an `origin` remote URL
  to use the correct SSH host alias.
- **Apply configuration** (File → Apply, `Ctrl+S`) safely merges changes into
  `~/.gitconfig` and `~/.ssh/config`: only the block between the app markers
  is rewritten, so any hand-authored entries are preserved.

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
python main.py
```

## Generated files

- `~/.git_profiles.json` — profiles + folder mappings (paths only, no keys).
- `~/.gitconfig-<profile>` — per-profile `[user]` block.
- `~/.gitconfig` — gains a managed block of `[includeIf "gitdir:<folder>/"]`
  entries between:

  ```
  # >>> git-config-application >>>
  ...
  # <<< git-config-application <<<
  ```
- `~/.ssh/config` — gains matching `Host github-<key_name>` blocks inside its
  own managed markers.

## Project layout

```
models/      Dataclasses: SSHKey, Profile, FolderMapping
services/    StorageService, SSHService, GitService
ui/          MainWindow, tabs and dialogs (PySide6)
main.py      Entry point
```

## Notes

- The app never stores private key material — only file paths.
- On Linux the `ssh-keygen` binary must be available on `PATH`.
- On the first run the generated SSH/Git config blocks are appended at the
  bottom of existing files; subsequent runs replace the managed block in place.
