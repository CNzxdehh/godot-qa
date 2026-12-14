import json

from godot_qa.models import DiagnosticEntry, SmokeCheckResult
from godot_qa.reporter import render_json_report, render_markdown_report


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
