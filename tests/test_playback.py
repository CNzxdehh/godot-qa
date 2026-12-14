import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from godot_qa import cli, playback, recorder, runner


def test_load_playback_script_valid_all_actions(tmp_path: Path) -> None:
    script_file = tmp_path / "playback.json"
    script_file.write_text(
        json.dumps(
            {
                "version": 1,
                "steps": [
                    {"action": "wait", "seconds": 0.5},
                    {"action": "key_down", "key": "W"},
                    {"action": "key_up", "key": "W"},
                    {"action": "key_press", "key": "Space", "duration": 0.1},
                    {"action": "mouse_click", "x": 100, "y": 200, "button": "right"},
                    {"action": "change_scene", "scene": "res://main.tscn"},
                ],
            }
        ),
        encoding="utf-8",
    )

    loaded = playback.load_playback_script(script_file)
    assert loaded.version == 1
    assert len(loaded.steps) == 6
    assert loaded.estimated_duration() == 0.65


def test_load_playback_script_rejects_invalid_action(tmp_path: Path) -> None:
    script_file = tmp_path / "bad.json"
    script_file.write_text(
        json.dumps({"version": 1, "steps": [{"action": "teleport"}]}),
        encoding="utf-8",
    )
    with pytest.raises(playback.PlaybackScriptError):
        playback.load_playback_script(script_file)


def test_load_playback_script_rejects_invalid_scene_path(tmp_path: Path) -> None:
    script_file = tmp_path / "bad_scene.json"
    script_file.write_text(
        json.dumps({"version": 1, "steps": [{"action": "change_scene", "scene": "main.tscn"}]}),
        encoding="utf-8",
    )
    with pytest.raises(playback.PlaybackScriptError):
        playback.load_playback_script(script_file)


def test_generate_gdscript_driver_embeds_scene_and_events(tmp_path: Path) -> None:
    script_file = tmp_path / "play.json"
    script_file.write_text(
        json.dumps(
            {
                "version": 1,
                "steps": [
                    {"action": "key_press", "key": "Space", "duration": 0.1},
                    {"action": "mouse_click", "x": 10, "y": 20, "button": "left"},
                ],
            }
        ),
        encoding="utf-8",
    )
    loaded = playback.load_playback_script(script_file)
    code = playback.generate_gdscript_driver(loaded, initial_scene="res://main.tscn")
    assert "extends SceneTree" in code
    assert "res://main.tscn" in code
    assert "Input.parse_input_event" in code
    assert "Space" in code


def test_run_smoke_check_with_input_script_uses_driver(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "project.godot").write_text("config_version=5\n", encoding="utf-8")
    script_file = tmp_path / "play.json"
    script_file.write_text(
        json.dumps({"version": 1, "steps": [{"action": "wait", "seconds": 0.1}]}),
        encoding="utf-8",
    )
    captured_cmds: list[list[str]] = []

    def fake_run(cmd, **_kwargs):
        captured_cmds.append(cmd)
        assert "--script" in cmd
        driver = Path(cmd[cmd.index("--script") + 1])
        assert driver.is_file()
        return SimpleNamespace(returncode=0, stdout="[godot-qa-playback] loaded 1\n", stderr="")

    monkeypatch.setattr(runner, "get_godot_version_string", lambda _b: "4.3.stable")
    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    res = runner.run_smoke_check(
        "/usr/bin/godot4",
        tmp_path,
        preheat=False,
        input_script=script_file,
    )
    assert res.passed is True
    assert len(captured_cmds) == 1
    assert "--script" in captured_cmds[0]


def test_record_movie_with_input_script_passes_script_flag(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "project.godot").write_text("config_version=5\n", encoding="utf-8")
    script_file = tmp_path / "play.json"
    script_file.write_text(
        json.dumps({"version": 1, "steps": [{"action": "key_press", "key": "Space"}]}),
        encoding="utf-8",
    )
    out_mp4 = tmp_path / "demo.mp4"
    saw_script = False

    def fake_run(cmd, **_kwargs):
        nonlocal saw_script
        if "--write-movie" in cmd:
            saw_script = "--script" in cmd
            avi_path = Path(cmd[cmd.index("--write-movie") + 1])
            avi_path.write_bytes(b"AVI")
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(recorder, "find_ffmpeg_binary", lambda _p=None: None)
    monkeypatch.setattr(recorder.subprocess, "run", fake_run)

    res = recorder.record_movie(
        "/usr/bin/godot4",
        tmp_path,
        out_mp4,
        duration=1.0,
        fps=30,
        input_script=script_file,
    )
    assert res.success is True
    assert saw_script is True


def test_cli_validate_script_subcommand(tmp_path: Path, capsys) -> None:
    script_file = tmp_path / "ok.json"
    script_file.write_text(
        json.dumps({"version": 1, "steps": [{"action": "wait", "seconds": 0.25}]}),
        encoding="utf-8",
    )

    rc = cli.main(["validate-script", str(script_file), "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["version"] == 1
    assert payload["step_count"] == 1
    assert payload["estimated_duration_seconds"] == 0.25


def test_parse_capture_times_and_driver_generation() -> None:
    assert playback.parse_capture_times("1.0, 0.2") == [0.2, 1.0]
    with pytest.raises(ValueError):
        playback.parse_capture_times("-0.5")
    with pytest.raises(ValueError):
        playback.parse_capture_times("0.2,")

    code = playback.generate_gdscript_driver(
        None,
        initial_scene="res://main.tscn",
        captures=[(0.2, "/tmp/cap_01.png")],
    )
    assert "RenderingServer.frame_post_draw.connect(_on_frame_post_draw)" in code
    assert "root.get_texture()" in code
    assert "/tmp/cap_01.png" in code


def test_run_smoke_check_capture_headless_guard_and_verification(
    tmp_path: Path, monkeypatch
) -> None:
    (tmp_path / "project.godot").write_text("config_version=5\n", encoding="utf-8")
    with pytest.raises(ValueError, match="--no-headless"):
        runner.run_smoke_check(
            "/usr/bin/godot4",
            tmp_path,
            headless=True,
            preheat=False,
            capture_at=[0.2],
        )

    cap_dir = tmp_path / "caps"

    def fake_run(cmd, **_kwargs):
        assert "--headless" not in cmd
        assert "--audio-driver" in cmd
        assert "--script" in cmd
        (cap_dir / "capture_01_000200ms.png").write_bytes(b"PNG")
        return SimpleNamespace(returncode=0, stdout="[godot-qa-capture] saved\n", stderr="")

    monkeypatch.setattr(runner, "get_godot_version_string", lambda _b: "4.3.stable")
    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    ok_res = runner.run_smoke_check(
        "/usr/bin/godot4",
        tmp_path,
        headless=False,
        preheat=False,
        capture_at=[0.2],
        capture_dir=cap_dir,
    )
    assert ok_res.passed is True
    assert len(ok_res.captured_images) == 1

    fail_res = runner.run_smoke_check(
        "/usr/bin/godot4",
        tmp_path,
        headless=False,
        preheat=False,
        capture_at=[0.2, 0.9],
        capture_dir=cap_dir,
    )
    assert fail_res.passed is False
    assert any(d.category == "capture_error" for d in fail_res.diagnostics)


def test_run_smoke_check_deletes_stale_captures(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "project.godot").write_text("config_version=5\n", encoding="utf-8")
    cap_dir = tmp_path / "caps"
    cap_dir.mkdir()
    stale = cap_dir / "capture_01_000200ms.png"
    stale.write_bytes(b"old")

    monkeypatch.setattr(runner, "get_godot_version_string", lambda _b: "4.3.stable")
    monkeypatch.setattr(
        runner.subprocess,
        "run",
        lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout="", stderr=""),
    )

    res = runner.run_smoke_check(
        "/usr/bin/godot4",
        tmp_path,
        headless=False,
        preheat=False,
        capture_at=[0.2],
        capture_dir=cap_dir,
    )

    assert not stale.exists()
    assert res.passed is False
    assert any(d.category == "capture_error" for d in res.diagnostics)
