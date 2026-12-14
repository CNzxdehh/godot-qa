import json
from pathlib import Path

from godot_qa import __version__, cli
from godot_qa.models import SmokeCheckResult


def test_version_constant() -> None:
    assert __version__ == "0.2.0"


def test_doctor_json_mode(tmp_path: Path, monkeypatch, capsys) -> None:
    (tmp_path / "project.godot").write_text("config_version=5\n", encoding="utf-8")
    monkeypatch.setattr(cli, "find_godot_binary", lambda _p=None: "/usr/bin/godot4")
    monkeypatch.setattr(cli, "get_godot_version_string", lambda _b: "4.3.stable.official")
    monkeypatch.setattr(cli, "find_ffmpeg_binary", lambda _p=None: "/usr/bin/ffmpeg")

    rc = cli.main(["doctor", "--project", str(tmp_path), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["godot_supported"] is True


def test_check_command_writes_reports(tmp_path: Path, monkeypatch) -> None:
    json_out = tmp_path / "out.json"
    md_out = tmp_path / "out.md"

    monkeypatch.setattr(cli, "_require_godot", lambda _p=None: "/usr/bin/godot4")
    monkeypatch.setattr(
        cli,
        "run_smoke_check",
        lambda *_a, **_kw: SmokeCheckResult(
            passed=True,
            project_dir=str(tmp_path),
            scene=None,
            godot_version="4.3.stable",
            exit_code=0,
            duration_seconds=1.2,
        ),
    )

    rc = cli.main(
        [
            "check",
            "--project",
            str(tmp_path),
            "--json-out",
            str(json_out),
            "--markdown-out",
            str(md_out),
        ]
    )
    assert rc == 0
    assert json_out.is_file()
    assert md_out.is_file()
    md_text = md_out.read_text(encoding="utf-8")
    assert "<!-- godot-qa-report -->" in md_text
    assert "PASSED" in md_text
