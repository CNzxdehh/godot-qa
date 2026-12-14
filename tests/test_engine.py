from pathlib import Path
from types import SimpleNamespace

import pytest

from godot_qa import engine
from godot_qa.engine import is_supported_godot_version, parse_godot_version, validate_project_dir


def test_parse_godot_version_variants() -> None:
    assert parse_godot_version("4.3.stable.official.77dcf97d8") == (4, 3, 0)
    assert parse_godot_version("4.7.2.stable.official") == (4, 7, 2)
    assert parse_godot_version("3.5.3.stable.official") == (3, 5, 3)
    assert parse_godot_version("") is None


def test_supported_godot_version_threshold() -> None:
    assert is_supported_godot_version((4, 3, 0)) is True
    assert is_supported_godot_version((4, 6, 1)) is True
    assert is_supported_godot_version((4, 2, 2)) is False
    assert is_supported_godot_version((3, 5, 3)) is False
    assert is_supported_godot_version(None) is False


def test_validate_project_dir(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        validate_project_dir(tmp_path)

    (tmp_path / "project.godot").write_text("config_version=5\n", encoding="utf-8")
    assert validate_project_dir(tmp_path) == tmp_path.resolve()


def test_godot_version_output_is_decoded_as_utf8(monkeypatch) -> None:
    seen_kwargs: dict[str, object] = {}

    def fake_run(cmd, **kwargs):
        seen_kwargs.update(kwargs)
        return SimpleNamespace(returncode=0, stdout="4.3.stable.official\n", stderr="")

    monkeypatch.setattr(engine.subprocess, "run", fake_run)

    assert engine.get_godot_version_string("/usr/bin/godot4") == "4.3.stable.official"
    assert seen_kwargs["encoding"] == "utf-8"
    assert seen_kwargs["errors"] == "replace"


def test_godot_4_8_version_parsing_and_support() -> None:
    parsed = parse_godot_version("4.8.stable.official")
    assert parsed == (4, 8, 0)
    assert is_supported_godot_version(parsed) is True
    assert parse_godot_version("4.8.1.stable.official") == (4, 8, 1)
