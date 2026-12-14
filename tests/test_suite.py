import json
from pathlib import Path

import pytest

from godot_qa import cli
from godot_qa.models import DiagnosticEntry, SmokeCheckResult
from godot_qa.suite import (
    SuiteConfigError,
    load_suite_config,
    render_suite_markdown,
    run_suite,
)
from godot_qa.visual_diff import encode_rgba_png


def test_load_suite_config_validation_errors(tmp_path: Path) -> None:
    bad_ver = tmp_path / "bad_ver.json"
    bad_ver.write_text(json.dumps({"version": 99, "tests": [{"name": "a"}]}), encoding="utf-8")
    with pytest.raises(SuiteConfigError, match="Unsupported suite version"):
        load_suite_config(bad_ver)

    empty = tmp_path / "empty.json"
    empty.write_text(json.dumps({"version": 1, "tests": []}), encoding="utf-8")
    with pytest.raises(SuiteConfigError, match="non-empty JSON array"):
        load_suite_config(empty)

    dup = tmp_path / "dup.json"
    dup.write_text(
        json.dumps({"version": 1, "tests": [{"name": "a"}, {"name": "a"}]}), encoding="utf-8"
    )
    with pytest.raises(SuiteConfigError, match="Duplicate test name"):
        load_suite_config(dup)

    half_vis = tmp_path / "half.json"
    half_vis.write_text(
        json.dumps({"version": 1, "tests": [{"name": "a", "baseline_image": "b.png"}]}),
        encoding="utf-8",
    )
    with pytest.raises(SuiteConfigError, match="both 'baseline_image' and 'current_image'"):
        load_suite_config(half_vis)


@pytest.mark.parametrize(
    ("test_fields", "expected"),
    [
        ({"fps": 0}, "fps.*positive integer"),
        ({"fps": 30.5}, "fps.*positive integer"),
        ({"visual_threshold": 2}, "visual_threshold.*between 0.0 and 1.0"),
        ({"visual_channel_tolerance": 300}, "visual_channel_tolerance.*between 0 and 255"),
        ({"input_script": "missing-playback.json"}, "input_script file not found"),
        (
            {"baseline_image": "missing-base.png", "current_image": "missing-current.png"},
            "baseline_image file not found",
        ),
    ],
)
def test_load_suite_config_rejects_invalid_runtime_controls(
    tmp_path: Path, test_fields: dict, expected: str
) -> None:
    cfg = tmp_path / "godot-qa.json"
    cfg.write_text(
        json.dumps({"version": 1, "tests": [{"name": "case", **test_fields}]}),
        encoding="utf-8",
    )
    with pytest.raises(SuiteConfigError, match=expected):
        load_suite_config(cfg)


def test_run_suite_batch_partial_failure_and_visual_diff(tmp_path: Path, monkeypatch) -> None:
    base_png = tmp_path / "base.png"
    curr_png = tmp_path / "curr.png"
    base_png.write_bytes(encode_rgba_png(2, 1, bytes([10, 10, 10, 255, 10, 10, 10, 255])))
    curr_png.write_bytes(encode_rgba_png(2, 1, bytes([250, 10, 10, 255, 10, 10, 10, 255])))

    cfg = tmp_path / "godot-qa.json"
    cfg.write_text(
        json.dumps(
            {
                "version": 1,
                "project_path": ".",
                "defaults": {"duration": 1.0, "preheat": True},
                "tests": [
                    {"name": "ok-scene", "scene": "res://main.tscn"},
                    {
                        "name": "visual-fail",
                        "scene": "res://secondary.tscn",
                        "baseline_image": "base.png",
                        "current_image": "curr.png",
                        "diff_out": "out/diff.png",
                        "visual_threshold": 0.1,
                    },
                    {"name": "smoke-fail", "scene": "res://broken.tscn"},
                ],
            }
        ),
        encoding="utf-8",
    )

    preheat_flags: list[bool] = []

    def fake_smoke(_bin, _proj, *, scene=None, preheat=True, **_kw):
        preheat_flags.append(preheat)
        is_broken = scene == "res://broken.tscn"
        return SmokeCheckResult(
            passed=not is_broken,
            project_dir=str(tmp_path),
            scene=scene,
            godot_version="4.3.stable",
            exit_code=1 if is_broken else 0,
            duration_seconds=0.5,
            preheated=preheat,
            diagnostics=[
                DiagnosticEntry(level="error", category="script_error", message="Boom")
            ]
            if is_broken
            else [],
        )

    monkeypatch.setattr("godot_qa.suite.run_smoke_check", fake_smoke)
    res = run_suite("/usr/bin/godot4", cfg)

    assert preheat_flags == [True, False, False]
    assert res.passed is False
    assert res.total_tests == 3
    assert res.passed_tests == 1
    assert res.failed_tests == 2
    assert res.results[0].passed is True
    assert res.results[1].passed is False
    assert res.results[1].visual is not None and res.results[1].visual.changed_pixels == 1
    assert (tmp_path / "out" / "diff.png").is_file()
    assert res.results[2].passed is False

    md = render_suite_markdown(res)
    assert "<!-- godot-qa-suite-report -->" in md
    assert "godot-qa Suite: FAILED (1/3 passed)" in md
    assert "`visual-fail`" in md


def test_suite_cli_subcommand_writes_reports(tmp_path: Path, monkeypatch, capsys) -> None:
    cfg = tmp_path / "godot-qa.json"
    cfg.write_text(
        json.dumps({"version": 1, "tests": [{"name": "main", "scene": "res://main.tscn"}]}),
        encoding="utf-8",
    )
    json_out = tmp_path / "suite.json"
    md_out = tmp_path / "suite.md"

    monkeypatch.setattr(cli, "_require_godot", lambda _p=None: "/usr/bin/godot4")
    monkeypatch.setattr(
        "godot_qa.suite.run_smoke_check",
        lambda *_a, **kw: SmokeCheckResult(
            passed=True,
            project_dir=str(tmp_path),
            scene=kw.get("scene"),
            godot_version="4.3.stable",
            exit_code=0,
            duration_seconds=0.4,
        ),
    )

    rc = cli.main(
        [
            "suite",
            "--config",
            str(cfg),
            "--json-out",
            str(json_out),
            "--markdown-out",
            str(md_out),
        ]
    )
    assert rc == 0
    assert "[godot-qa] SUITE PASSED" in capsys.readouterr().out
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["passed"] is True and payload["total_tests"] == 1
    assert "godot-qa Suite: PASSED (1/1 passed)" in md_out.read_text(encoding="utf-8")


def test_action_yml_suite_integration_wiring() -> None:
    action_text = (Path(__file__).resolve().parent.parent / "action.yml").read_text(
        encoding="utf-8"
    )
    assert "suite-config:" in action_text
    assert "suite-artifact-name:" in action_text
    assert "python -m godot_qa.cli suite" in action_text
    assert "if: ${{ inputs.suite-config == '' }}" in action_text
    assert "if: ${{ inputs.suite-config != '' }}" in action_text
    assert "if: ${{ always() && inputs.suite-config != '' }}" in action_text
    assert "INPUT_SUITE_CONFIG" in action_text
    assert "steps.run-suite.outputs.passed" in action_text
    assert "<!-- godot-qa-suite-report -->" in action_text
    assert "<!-- godot-qa-report -->" in action_text


def test_suite_capture_validation_and_reporting(tmp_path: Path, monkeypatch) -> None:
    bad_cfg = tmp_path / "bad_cap.json"
    bad_cfg.write_text(
        json.dumps(
            {
                "version": 1,
                "tests": [{"name": "a", "headless": True, "capture_at": [0.3]}],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(SuiteConfigError, match="'headless': false"):
        load_suite_config(bad_cfg)

    ok_cfg = tmp_path / "ok_cap.json"
    ok_cfg.write_text(
        json.dumps(
            {
                "version": 1,
                "defaults": {"headless": False, "capture_dir": "screens"},
                "tests": [{"name": "intro", "scene": "res://main.tscn", "capture_at": [0.25]}],
            }
        ),
        encoding="utf-8",
    )
    seen: dict[str, object] = {}

    def fake_smoke(_bin, _proj, **kw):
        seen.update(kw)
        return SmokeCheckResult(
            passed=True,
            project_dir=str(tmp_path),
            scene=kw.get("scene"),
            godot_version="4.3.stable",
            exit_code=0,
            duration_seconds=0.4,
            captured_images=[str(tmp_path / "screens" / "intro_01_000250ms.png")],
        )

    monkeypatch.setattr("godot_qa.suite.run_smoke_check", fake_smoke)
    res = run_suite("/usr/bin/godot4", ok_cfg)
    assert res.passed is True
    assert seen["headless"] is False
    assert seen["capture_at"] == [0.25]
    assert seen["capture_prefix"] == "intro"
    assert len(res.to_dict()["results"][0]["captured_images"]) == 1
    md = render_suite_markdown(res)
    assert "### Captured Screenshots" in md
    assert "intro_01_000250ms.png" in md


def test_action_yml_capture_integration_wiring() -> None:
    action_text = (Path(__file__).resolve().parent.parent / "action.yml").read_text(
        encoding="utf-8"
    )
    assert "capture-at:" in action_text
    assert "capture-dir:" in action_text
    assert "capture-artifact-name:" in action_text
    assert "--no-headless --capture-at" in action_text
    assert "Upload captured screenshot artifacts" in action_text
    assert "xvfb-run -a python -m godot_qa.cli" in action_text
    assert "NEEDS_DISPLAY" in action_text
