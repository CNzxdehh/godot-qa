import json
from pathlib import Path

from godot_qa import __version__, cli
from godot_qa.models import DiagnosticEntry, SmokeCheckResult
from godot_qa.visual_diff import encode_rgba_png


def test_version_constant() -> None:
    assert __version__ == "0.8.0"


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


def test_check_command_writes_reports(tmp_path: Path, monkeypatch, capsys) -> None:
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
            diagnostics=[
                DiagnosticEntry(
                    level="warning",
                    category="engine_warning",
                    message="Minor warning",
                    source="res://main.gd",
                    line=5,
                )
            ],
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
    out = capsys.readouterr().out
    assert "::warning" not in out
    assert json_out.is_file()
    assert md_out.is_file()
    md_text = md_out.read_text(encoding="utf-8")
    assert "<!-- godot-qa-report -->" in md_text
    assert "PASSED" in md_text


def test_check_command_emits_github_annotations_when_enabled(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(cli, "_require_godot", lambda _p=None: "/usr/bin/godot4")
    monkeypatch.setattr(
        cli,
        "run_smoke_check",
        lambda *_a, **_kw: SmokeCheckResult(
            passed=False,
            project_dir=str(tmp_path),
            scene="res://main.tscn",
            godot_version="4.3.stable",
            exit_code=0,
            duration_seconds=0.8,
            diagnostics=[
                DiagnosticEntry(
                    level="error",
                    category="script_error",
                    message="Division by zero",
                    source="res://main.gd",
                    line=12,
                )
            ],
        ),
    )

    rc = cli.main(["check", "--project", str(tmp_path), "--github-annotations"])
    assert rc == 1
    out = capsys.readouterr().out
    assert "[godot-qa] FAILED" in out
    assert "::error file=" in out
    assert "line=12,title=godot-qa (script_error)::Division by zero" in out


def test_visual_diff_cli_writes_json_and_diff_png(tmp_path: Path, capsys) -> None:
    base = tmp_path / "base.png"
    curr = tmp_path / "curr.png"
    diff = tmp_path / "diff.png"
    json_out = tmp_path / "diff.json"

    base.write_bytes(encode_rgba_png(2, 1, bytes([0, 0, 0, 255, 0, 0, 0, 255])))
    curr.write_bytes(encode_rgba_png(2, 1, bytes([255, 0, 0, 255, 0, 0, 0, 255])))

    rc = cli.main(
        [
            "visual-diff",
            "--baseline",
            str(base),
            "--current",
            str(curr),
            "--diff-out",
            str(diff),
            "--json-out",
            str(json_out),
            "--threshold",
            "0.1",
        ]
    )
    assert rc == 1
    out = capsys.readouterr().out
    assert "[godot-qa] FAILED" in out
    assert diff.is_file()
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["passed"] is False
    assert payload["changed_pixels"] == 1
    assert payload["changed_ratio"] == 0.5


def test_check_command_capture_at_rejects_headless(tmp_path: Path, capsys) -> None:
    rc = cli.main(["check", "--project", str(tmp_path), "--capture-at", "0.2,1.0"])
    assert rc == 2
    assert "--no-headless" in capsys.readouterr().err


def test_check_command_capture_at_forwards_options(tmp_path: Path, monkeypatch, capsys) -> None:
    seen: dict[str, object] = {}
    cap_png = tmp_path / "screens" / "capture_01_000200ms.png"

    def fake_smoke(*_a, **kw):
        seen.update(kw)
        return SmokeCheckResult(
            passed=True,
            project_dir=str(tmp_path),
            scene="res://main.tscn",
            godot_version="4.3.stable",
            exit_code=0,
            duration_seconds=0.5,
            captured_images=[str(cap_png)],
        )

    monkeypatch.setattr(cli, "_require_godot", lambda _p=None: "/usr/bin/godot4")
    monkeypatch.setattr(cli, "run_smoke_check", fake_smoke)

    rc = cli.main(
        [
            "check",
            "--project",
            str(tmp_path),
            "--no-headless",
            "--capture-at",
            "1.0,0.2",
            "--capture-dir",
            str(tmp_path / "screens"),
        ]
    )
    assert rc == 0
    assert seen["headless"] is False
    assert seen["capture_at"] == [0.2, 1.0]
    assert seen["capture_dir"] == str(tmp_path / "screens")
    assert "captures=1" in capsys.readouterr().out
