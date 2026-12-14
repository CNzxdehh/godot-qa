"""JSON and GitHub-flavored Markdown report generators."""

from __future__ import annotations

import json
from pathlib import Path

from godot_qa.models import SmokeCheckResult


def render_json_report(result: SmokeCheckResult) -> str:
    """Render a formatted JSON report suitable for CI and AI agents."""
    return json.dumps(result.to_dict(), indent=2, ensure_ascii=False) + "\n"


def render_markdown_report(result: SmokeCheckResult) -> str:
    """Render a concise GitHub PR comment Markdown report."""
    status_label = "PASSED" if result.passed else "FAILED"
    lines = [
        "<!-- godot-qa-report -->",
        f"## godot-qa Smoke Check: {status_label}",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| Godot Version | `{result.godot_version or 'unknown'}` |",
        f"| Scene | `{result.scene or 'main scene'}` |",
        f"| Duration | `{result.duration_seconds:.2f}s` |",
        f"| Exit Code | `{result.exit_code}` |",
        f"| Errors | `{result.error_count}` |",
        f"| Warnings | `{result.warning_count}` |",
        "",
    ]

    if result.diagnostics:
        lines.extend(
            [
                "### Diagnostics",
                "",
                "| Level | Category | Location | Message |",
                "| :--- | :--- | :--- | :--- |",
            ]
        )
        for diag in result.diagnostics:
            if diag.source and diag.line:
                loc = f"`{diag.source}:{diag.line}`"
            elif diag.source:
                loc = f"`{diag.source}`"
            else:
                loc = "-"
            safe_msg = diag.message.replace("|", "\\|")
            lines.append(f"| `{diag.level}` | `{diag.category}` | {loc} | {safe_msg} |")
        lines.append("")

    if result.raw_log_excerpt and not result.passed:
        lines.extend(
            [
                "<details>",
                "<summary>Godot log excerpt</summary>",
                "",
                "```text",
                result.raw_log_excerpt,
                "```",
                "</details>",
                "",
            ]
        )

    return "\n".join(lines)


def write_reports(
    result: SmokeCheckResult,
    *,
    json_out: str | Path | None = None,
    markdown_out: str | Path | None = None,
) -> None:
    """Persist JSON and/or Markdown reports to disk."""
    if json_out:
        path = Path(json_out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_json_report(result), encoding="utf-8")
    if markdown_out:
        path = Path(markdown_out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render_markdown_report(result), encoding="utf-8")
