import json
from pathlib import Path

from godot_qa.models import DiagnosticEntry, SmokeCheckResult
from godot_qa.reporter import (
    append_visual_diff_markdown,
    render_github_annotations,
    render_json_report,
    render_markdown_report,
    render_visual_diff_markdown,
)


def test_render_json_and_markdown_reports() -> None:
    result = SmokeCheckResult(
        passed=False,
        project_dir="/repo/game",
        scene="res://main.tscn",
        godot_version="4.3.stable",
        exit_code=0,
        duration_seconds=3.45,
        preheated=True,
        diagnostics=[
            DiagnosticEntry(
                level="error",
                category="script_error",
                message="Division by zero",
                source="res://main.gd",
                line=17,
            )
        ],
        raw_log_excerpt="SCRIPT ERROR: Division by zero",
    )

    parsed = json.loads(render_json_report(result))
    assert parsed["passed"] is False
    assert parsed["error_count"] == 1
    assert parsed["diagnostics"][0]["source"] == "res://main.gd"

    md = render_markdown_report(result)
    assert "godot-qa Smoke Check: FAILED" in md
    assert "`res://main.gd:17`" in md
    assert "Division by zero" in md


def test_render_github_annotations_maps_paths_and_escapes(tmp_path: Path) -> None:
    project_dir = tmp_path / "examples" / "demo_project"
    project_dir.mkdir(parents=True)
    result = SmokeCheckResult(
        passed=False,
        project_dir=str(project_dir),
        scene="res://main.tscn",
        godot_version="4.3.stable",
        exit_code=0,
        duration_seconds=1.5,
        diagnostics=[
            DiagnosticEntry(
                level="error",
                category="script_error",
                message="100% failed\nnext line",
                source="res://scripts/player.gd",
                line=42,
            ),
            DiagnosticEntry(
                level="warning",
                category="engine_warning",
                message="Unused variable 'x'",
                source=None,
                line=None,
            ),
        ],
    )

    annotations = render_github_annotations(result, repo_root=tmp_path)
    assert annotations == [
        "::error file=examples/demo_project/scripts/player.gd,line=42,"
        "title=godot-qa (script_error)::100%25 failed%0Anext line",
        "::warning title=godot-qa (engine_warning)::Unused variable 'x'",
    ]


def test_render_github_annotations_emits_fallback_on_crash() -> None:
    result = SmokeCheckResult(
        passed=False,
        project_dir="/repo/game",
        scene=None,
        godot_version="4.3.stable",
        exit_code=124,
        duration_seconds=20.0,
        timed_out=True,
        diagnostics=[],
    )

    annotations = render_github_annotations(result)
    assert len(annotations) == 1
    assert annotations[0].startswith("::error title=godot-qa::Smoke check timed out")


def test_render_and_append_visual_diff_markdown(tmp_path: Path) -> None:
    diff_payload = {
        "passed": False,
        "width": 1280,
        "height": 720,
        "total_pixels": 921600,
        "changed_pixels": 9216,
        "changed_ratio": 0.01,
        "mean_abs_delta": 1.25,
        "threshold": 0.005,
    }
    section = render_visual_diff_markdown(
        diff_payload,
        artifact_name="godot-qa-visual-diff",
        artifact_url="https://example.com/runs/123#artifacts",
    )
    assert "### Visual Regression Check: FAILED" in section
    assert "`1280x720`" in section
    assert "[godot-qa-visual-diff](https://example.com/runs/123#artifacts)" in section

    md_path = tmp_path / "qa-report.md"
    json_path = tmp_path / "visual-diff.json"
    md_path.write_text(
        "<!-- godot-qa-report -->\n## godot-qa Smoke Check: PASSED\n", encoding="utf-8"
    )
    json_path.write_text(json.dumps(diff_payload), encoding="utf-8")

    append_visual_diff_markdown(
        md_path,
        json_path,
        artifact_name="godot-qa-visual-diff",
        artifact_url="https://example.com/runs/123#artifacts",
    )
    merged = md_path.read_text(encoding="utf-8")
    assert "<!-- godot-qa-report -->" in merged
    assert "### Visual Regression Check: FAILED" in merged
