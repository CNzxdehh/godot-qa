"""JSON, GitHub-flavored Markdown, and GitHub Actions annotation report generators."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from godot_qa.models import SmokeCheckResult


def _escape_annotation_data(value: str) -> str:
    """Escape message text for GitHub Actions workflow commands."""
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _escape_annotation_property(value: str) -> str:
    """Escape property values for GitHub Actions workflow commands."""
    return (
        _escape_annotation_data(value)
        .replace(":", "%3A")
        .replace(",", "%2C")
    )


def _resolve_annotation_file(
    source: str | None,
    project_dir: str,
    repo_root: Path | None = None,
) -> str | None:
    """Map a Godot diagnostic source path (e.g. res://main.gd) to a repo-relative POSIX path."""
    if not source:
        return None
    if source.startswith("res://"):
        rel_script = source[len("res://") :].lstrip("/")
        if not rel_script:
            return None
        if repo_root is not None:
            try:
                candidate = (Path(project_dir).resolve() / rel_script).resolve()
                return candidate.relative_to(repo_root.resolve()).as_posix()
            except ValueError:
                return rel_script
        return rel_script
    return source.replace("\\", "/")


def render_github_annotations(
    result: SmokeCheckResult,
    *,
    repo_root: str | Path | None = None,
) -> list[str]:
    """Render GitHub Actions workflow annotation lines for smoke check diagnostics."""
    root_path = Path(repo_root) if repo_root is not None else None
    lines: list[str] = []
    has_error_annotation = False

    for diag in result.diagnostics:
        if diag.level == "error":
            cmd = "error"
            has_error_annotation = True
        elif diag.level == "warning":
            cmd = "warning"
        else:
            cmd = "notice"

        props: list[str] = []
        file_path = _resolve_annotation_file(diag.source, result.project_dir, root_path)
        if file_path:
            props.append(f"file={_escape_annotation_property(file_path)}")
        if diag.line is not None and diag.line > 0:
            props.append(f"line={diag.line}")
        props.append(f"title={_escape_annotation_property(f'godot-qa ({diag.category})')}")

        prop_str = f" {','.join(props)}" if props else ""
        lines.append(f"::{cmd}{prop_str}::{_escape_annotation_data(diag.message)}")

    if not result.passed and not has_error_annotation:
        reason = (
            f"Smoke check timed out after {result.duration_seconds:.2f}s"
            if result.timed_out
            else f"Smoke check failed with exit code {result.exit_code}"
        )
        lines.append(f"::error title=godot-qa::{_escape_annotation_data(reason)}")

    return lines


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


def render_visual_diff_markdown(
    diff_data: dict[str, Any],
    *,
    artifact_name: str | None = None,
    artifact_url: str | None = None,
) -> str:
    """Render a Markdown summary section for a visual-diff JSON report."""
    status_label = "PASSED" if diff_data.get("passed") else "FAILED"
    width = diff_data.get("width", 0)
    height = diff_data.get("height", 0)
    changed = diff_data.get("changed_pixels", 0)
    total = diff_data.get("total_pixels", 0)
    ratio = float(diff_data.get("changed_ratio", 0.0))
    threshold = float(diff_data.get("threshold", 0.0))
    mean_delta = float(diff_data.get("mean_abs_delta", 0.0))

    lines = [
        f"### Visual Regression Check: {status_label}",
        "",
        "| Metric | Value |",
        "| :--- | :--- |",
        f"| Dimensions | `{width}x{height}` |",
        f"| Changed Pixels | `{changed} / {total}` (`{ratio:.4%}`) |",
        f"| Threshold | `{threshold:.4%}` |",
        f"| Mean Abs Delta | `{mean_delta:.4f}` |",
    ]
    if artifact_url:
        label = artifact_name or "Workflow Artifacts"
        lines.append(f"| Diff Artifact | [{label}]({artifact_url}) |")
    lines.append("")
    return "\n".join(lines)


def append_visual_diff_markdown(
    markdown_path: str | Path,
    visual_json_path: str | Path,
    *,
    artifact_name: str | None = None,
    artifact_url: str | None = None,
) -> None:
    """Append a visual diff summary section to an existing Markdown report."""
    md_p = Path(markdown_path)
    json_p = Path(visual_json_path)
    if not md_p.is_file() or not json_p.is_file():
        return
    diff_data = json.loads(json_p.read_text(encoding="utf-8"))
    section = render_visual_diff_markdown(
        diff_data, artifact_name=artifact_name, artifact_url=artifact_url
    )
    existing = md_p.read_text(encoding="utf-8").rstrip()
    md_p.write_text(f"{existing}\n\n{section}", encoding="utf-8")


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
