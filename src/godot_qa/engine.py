"""Godot 4.3+ executable discovery, version parsing, and environment checks."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

MIN_GODOT_VERSION = (4, 3)

_VERSION_RE = re.compile(r"(?P<major>\d+)\.(?P<minor>\d+)(?:\.(?P<patch>\d+))?")


def parse_godot_version(raw_output: str) -> tuple[int, int, int] | None:
    """Parse major.minor.patch from `godot --version` output."""
    text = raw_output.strip()
    if not text:
        return None
    match = _VERSION_RE.search(text)
    if not match:
        return None
    major = int(match.group("major"))
    minor = int(match.group("minor"))
    patch = int(match.group("patch") or 0)
    return (major, minor, patch)


def is_supported_godot_version(version: tuple[int, int, int] | None) -> bool:
    """Return True if version is Godot 4.3 or newer."""
    if version is None:
        return False
    return (version[0], version[1]) >= MIN_GODOT_VERSION


def find_godot_binary(explicit_path: str | None = None) -> str | None:
    """Locate a Godot 4 binary via explicit flag, GODOT_BIN env var, or PATH."""
    candidates: list[str] = []
    if explicit_path:
        candidates.append(explicit_path)
    env_bin = os.environ.get("GODOT_BIN")
    if env_bin:
        candidates.append(env_bin)

    for candidate in candidates:
        path = Path(candidate)
        if path.is_file():
            return str(path.resolve())
        resolved = shutil.which(candidate)
        if resolved:
            return resolved

    for name in ("godot4", "godot", "godot-console", "Godot_v4.3-stable_win64.exe"):
        resolved = shutil.which(name)
        if resolved:
            return resolved

    return None


def get_godot_version_string(godot_bin: str, timeout: int = 15) -> str:
    """Invoke `godot --version` and return the stripped output."""
    proc = subprocess.run(
        [godot_bin, "--version"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    output = (proc.stdout or proc.stderr or "").strip()
    return output.splitlines()[0] if output else ""


def find_ffmpeg_binary(explicit_path: str | None = None) -> str | None:
    """Locate FFmpeg on the system."""
    if explicit_path:
        path = Path(explicit_path)
        if path.is_file():
            return str(path.resolve())
        resolved = shutil.which(explicit_path)
        if resolved:
            return resolved
    return shutil.which("ffmpeg")


def validate_project_dir(project_dir: str | Path) -> Path:
    """Ensure the given directory exists and contains project.godot."""
    path = Path(project_dir).resolve()
    if not path.is_dir():
        raise FileNotFoundError(f"Project directory does not exist: {path}")
    if not (path / "project.godot").is_file():
        raise FileNotFoundError(f"No project.godot found in: {path}")
    return path
