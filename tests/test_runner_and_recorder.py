from pathlib import Path
from types import SimpleNamespace

from godot_qa import exporter, recorder, runner


def test_run_smoke_check_passes_with_preheat(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "project.godot").write_text("config_version=5\n", encoding="utf-8")
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        assert kwargs.get("encoding") == "utf-8"
        assert kwargs.get("errors") == "replace"
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stdout="Godot Engine v4.3.stable\n", stderr="")

    monkeypatch.setattr(runner, "get_godot_version_string", lambda _b: "4.3.stable.official")
    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    res = runner.run_smoke_check("/usr/bin/godot4", tmp_path, duration=2.0, fps=30)
    assert res.passed is True
    assert res.preheated is True
    assert res.error_count == 0
    assert len(calls) == 2
    assert "--import" in calls[0]
    assert "--quit-after" in calls[1]
    assert "60" in calls[1]


def test_run_smoke_check_fails_on_script_error(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "project.godot").write_text("config_version=5\n", encoding="utf-8")

    def fake_run(cmd, **_kwargs):
        stderr = "SCRIPT ERROR: Nil base\n   at: _ready (res://main.gd:4)\n"
        return SimpleNamespace(returncode=0, stdout="", stderr=stderr)

    monkeypatch.setattr(runner, "get_godot_version_string", lambda _b: "4.3.stable")
    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    res = runner.run_smoke_check("/usr/bin/godot4", tmp_path, preheat=False)
    assert res.passed is False
    assert res.error_count == 1
    assert res.diagnostics[0].source == "res://main.gd"
    assert res.diagnostics[0].line == 4


def test_record_movie_generates_mp4_gif_and_keyframe(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "project.godot").write_text("config_version=5\n", encoding="utf-8")
    out_mp4 = tmp_path / "artifacts" / "demo.mp4"

    def fake_run(cmd, **_kwargs):
        if "--write-movie" in cmd:
            avi_path = Path(cmd[cmd.index("--write-movie") + 1])
            avi_path.write_bytes(b"AVI")
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        Path(cmd[-1]).write_bytes(b"MEDIA")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(recorder, "find_ffmpeg_binary", lambda _p=None: "/usr/bin/ffmpeg")
    monkeypatch.setattr(recorder.subprocess, "run", fake_run)

    res = recorder.record_movie(
        "/usr/bin/godot4", tmp_path, out_mp4, duration=2.0, fps=30, make_gif=True
    )
    assert res.success is True
    assert res.frames == 60
    assert res.mp4_path and Path(res.mp4_path).is_file()
    assert res.gif_path and Path(res.gif_path).is_file()
    assert res.keyframe_path and Path(res.keyframe_path).is_file()


def test_run_gated_export_blocks_when_smoke_fails(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "project.godot").write_text("config_version=5\n", encoding="utf-8")
    monkeypatch.setattr(
        exporter,
        "run_smoke_check",
        lambda *_a, **_kw: runner.SmokeCheckResult(
            passed=False,
            project_dir=str(tmp_path),
            scene=None,
            godot_version="4.3.stable",
            exit_code=1,
            duration_seconds=1.0,
        ),
    )

    res = exporter.run_gated_export(
        "/usr/bin/godot4", tmp_path, "Windows Desktop", tmp_path / "out.exe"
    )
    assert res.success is False
    assert res.exit_code == 1
    assert "blocked" in (res.error_message or "").lower()
