"""SHA512 checksum parsing and archive verification for Godot releases."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

_SHA512_LINE_RE = re.compile(r"^([0-9a-fA-F]{128})\s+\*?(.+?)\s*$")


class ChecksumVerificationError(ValueError):
    """Raised when an archive fails SHA512 checksum verification."""


def parse_sha512_sums(content: str) -> dict[str, str]:
    """Parse a Godot release SHA512-SUMS.txt file into a {filename: digest} mapping."""
    sums: dict[str, str] = {}
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        match = _SHA512_LINE_RE.match(line)
        if not match:
            continue
        digest, filename = match.group(1).lower(), match.group(2).strip()
        sums[filename] = digest
    return sums


def compute_sha512(file_path: str | Path) -> str:
    """Compute the lowercase hex SHA512 digest of a file."""
    path = Path(file_path)
    hasher = hashlib.sha512()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def verify_archive_sha512(
    file_path: str | Path,
    sums_content: str,
    *,
    expected_filename: str | None = None,
) -> str:
    """Verify a downloaded archive against a SHA512-SUMS.txt payload.

    Returns the verified lowercase SHA512 hex digest on success, or raises
    ChecksumVerificationError if the entry is missing or the digest mismatches.
    """
    path = Path(file_path)
    target_name = expected_filename or path.name
    sums = parse_sha512_sums(sums_content)
    expected = sums.get(target_name)
    if not expected:
        raise ChecksumVerificationError(
            f"SHA512-SUMS.txt does not contain an entry for '{target_name}'."
        )

    actual = compute_sha512(path)
    if actual != expected:
        raise ChecksumVerificationError(
            f"SHA512 checksum mismatch for '{target_name}': "
            f"expected {expected}, got {actual}."
        )
    return actual
