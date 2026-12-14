import hashlib
from pathlib import Path

import pytest

from godot_qa.checksum import (
    ChecksumVerificationError,
    compute_sha512,
    parse_sha512_sums,
    verify_archive_sha512,
)


def test_parse_sha512_sums_handles_standard_and_binary_formats() -> None:
    digest_a = "A" * 128
    digest_b = "b" * 128
    content = (
        "# comment line\n"
        "\n"
        f"{digest_a}  Godot_v4.3-stable_linux.x86_64.zip\n"
        f"{digest_b} *Godot_v4.3-stable_win64.exe.zip\n"
        "not-a-valid-line\n"
    )
    parsed = parse_sha512_sums(content)
    assert parsed == {
        "Godot_v4.3-stable_linux.x86_64.zip": "a" * 128,
        "Godot_v4.3-stable_win64.exe.zip": "b" * 128,
    }


def test_verify_archive_sha512_success(tmp_path: Path) -> None:
    archive = tmp_path / "Godot_v4.3-stable_win64.exe.zip"
    payload = b"godot-binary-zip-content"
    archive.write_bytes(payload)
    expected = hashlib.sha512(payload).hexdigest()

    sums_text = f"{expected}  Godot_v4.3-stable_win64.exe.zip\n"
    assert compute_sha512(archive) == expected
    assert verify_archive_sha512(archive, sums_text) == expected


def test_verify_archive_sha512_mismatch_raises(tmp_path: Path) -> None:
    archive = tmp_path / "Godot_v4.3-stable_linux.x86_64.zip"
    archive.write_bytes(b"tampered-content")
    wrong_digest = "0" * 128
    sums_text = f"{wrong_digest}  Godot_v4.3-stable_linux.x86_64.zip\n"

    with pytest.raises(ChecksumVerificationError, match="SHA512 checksum mismatch"):
        verify_archive_sha512(archive, sums_text)


def test_verify_archive_sha512_missing_entry_raises(tmp_path: Path) -> None:
    archive = tmp_path / "Godot_v4.3-stable_win64.exe.zip"
    archive.write_bytes(b"valid-content")
    sums_text = f"{'1' * 128}  Godot_v4.3-stable_linux.x86_64.zip\n"

    with pytest.raises(ChecksumVerificationError, match="does not contain an entry"):
        verify_archive_sha512(archive, sums_text)
