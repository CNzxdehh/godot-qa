"""Command-line interface for godot-qa."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from godot_qa import __version__
from godot_qa.engine import (
    find_ffmpeg_binary,
    find_godot_binary,
    get_godot_version_string,
    is_supported_godot_version,
    parse_godot_version,
)
from godot_qa.exporter import parse_export_presets, run_gated_export
from godot_qa.models import DoctorResult
from godot_qa.playback import (
    PlaybackScriptError,
    load_playback_script,
    parse_capture_times,
)
from godot_qa.recorder import record_movie
from godot_qa.reporter import render_github_annotations, write_reports
from godot_qa.runner import run_smoke_check
from godot_qa.suite import (
    SuiteConfigError,
    load_suite_config,
    run_suite,
    write_suite_reports,
)
from godot_qa.visual_diff import VisualDiffError, compare_pngs


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="godot-qa",
        description=(
            "Automated smoke testing, Movie Maker recording, "
            "and gated export for Godot 4.3+."
        ),
    )
    parser.add_argument("--version", action="version", version=f"godot-qa {__version__}")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # doctor
    p_doc = subparsers.add_parser(
        "doctor", help="Inspect local Godot 4, FFmpeg, and project setup."
    )
    p_doc.add_argument("--project", default=".", help="Path to Godot project directory.")
    p_doc.add_argument("--godot-bin", default=None, help="Explicit path to Godot 4 binary.")
    p_doc.add_argument(
        "--json", action="store_true", dest="as_json", help="Print machine-readable JSON."
    )

    # check
    p_chk = subparsers.add_parser(
        "check", help="Pre-heat imports and run a headless smoke check."
    )
    p_chk.add_argument("--project", default=".", help="Path to Godot project directory.")
    p_chk.add_argument("--scene", default=None, help="Optional scene path (e.g. res://main.tscn).")
    p_chk.add_argument("--duration", type=float, default=4.0, help="Run duration in seconds.")
    p_chk.add_argument("--fps", type=int, default=30, help="Fixed simulation FPS.")
    p_chk.add_argument("--godot-bin", default=None, help="Explicit path to Godot 4 binary.")
    p_chk.add_argument(
        "--no-headless", action="store_true", help="Run with display window enabled."
    )
    p_chk.add_argument(
        "--no-preheat", action="store_true", help="Skip `--import` cache pre-heat."
    )
    p_chk.add_argument(
        "--fail-on-warning", action="store_true", help="Fail if warnings are logged."
    )
    p_chk.add_argument(
        "--input-script", default=None, help="Path to declarative JSON playback script."
    )
    p_chk.add_argument(
        "--capture-at",
        default=None,
        help="Comma-separated timestamps in seconds to capture PNGs (requires --no-headless).",
    )
    p_chk.add_argument(
        "--capture-dir",
        default=None,
        help="Output directory for captured PNG screenshots (default: .godot-qa/captures).",
    )
    p_chk.add_argument(
        "--github-annotations",
        action="store_true",
        help="Emit GitHub Actions workflow annotations (::error / ::warning) for diagnostics.",
    )
    p_chk.add_argument("--json-out", default=None, help="Write structured JSON report to path.")
    p_chk.add_argument("--markdown-out", default=None, help="Write PR Markdown report to path.")

    # record
    p_rec = subparsers.add_parser(
        "record", help="Capture deterministic footage via Movie Maker + FFmpeg."
    )
    p_rec.add_argument("--project", default=".", help="Path to Godot project directory.")
    p_rec.add_argument("--scene", default=None, help="Optional scene path to record.")
    p_rec.add_argument(
        "--duration", type=float, default=5.0, help="Recording duration in seconds."
    )
    p_rec.add_argument("--fps", type=int, default=30, help="Fixed Movie Maker FPS.")
    p_rec.add_argument("--resolution", default="1280x720", help="Window resolution (WxH).")
    p_rec.add_argument("--output", default=".godot-qa/demo.mp4", help="Output video path.")
    p_rec.add_argument(
        "--gif", action="store_true", help="Also generate a palette-optimized GIF."
    )
    p_rec.add_argument("--godot-bin", default=None, help="Explicit path to Godot 4 binary.")
    p_rec.add_argument(
        "--input-script", default=None, help="Path to declarative JSON playback script."
    )
    p_rec.add_argument("--ffmpeg-bin", default=None, help="Explicit path to FFmpeg binary.")

    # export
    p_exp = subparsers.add_parser(
        "export", help="Run smoke check gate and export a Godot preset."
    )
    p_exp.add_argument("--project", default=".", help="Path to Godot project directory.")
    p_exp.add_argument(
        "--preset", required=True, help="Export preset name from export_presets.cfg."
    )
    p_exp.add_argument("--output", required=True, help="Export destination file path.")
    p_exp.add_argument(
        "--debug", action="store_true", help="Export a debug build instead of release."
    )
    p_exp.add_argument(
        "--skip-smoke", action="store_true", help="Skip pre-export smoke check gate."
    )
    p_exp.add_argument("--godot-bin", default=None, help="Explicit path to Godot 4 binary.")

    # validate-script
    p_val = subparsers.add_parser(
        "validate-script", help="Validate a declarative JSON input playback script."
    )
    p_val.add_argument("script", help="Path to the JSON playback script.")
    p_val.add_argument(
        "--json", action="store_true", dest="as_json", help="Print machine-readable JSON."
    )

    # visual-diff
    p_vis = subparsers.add_parser(
        "visual-diff", help="Compare two 8-bit RGB/RGBA PNGs for visual regression."
    )
    p_vis.add_argument("--baseline", required=True, help="Path to baseline PNG image.")
    p_vis.add_argument("--current", required=True, help="Path to current PNG image.")
    p_vis.add_argument(
        "--diff-out", default=None, help="Optional path to write highlighted diff PNG."
    )
    p_vis.add_argument(
        "--threshold",
        type=float,
        default=0.0,
        help="Maximum allowed changed pixel ratio between 0.0 and 1.0 (default: 0.0).",
    )
    p_vis.add_argument(
        "--channel-tolerance",
        type=int,
        default=0,
        help="Per-channel delta (0-255) ignored before counting a pixel as changed.",
    )
    p_vis.add_argument(
        "--json-out", default=None, help="Write structured JSON diff report to path."
    )

    # suite
    p_suite = subparsers.add_parser(
        "suite",
        help="Run a multi-scene test suite defined in a godot-qa.json config file.",
    )
    p_suite.add_argument(
        "--config",
        default="godot-qa.json",
        help="Path to suite JSON config file (default: godot-qa.json).",
    )
    p_suite.add_argument("--godot-bin", default=None, help="Path to Godot 4 executable.")
    p_suite.add_argument(
        "--json-out",
        default=None,
        help="Write aggregated suite JSON report to path.",
    )
    p_suite.add_argument(
        "--markdown-out",
        default=None,
        help="Write aggregated PR-ready Markdown suite report to path.",
    )

    return parser


def _require_godot(explicit_path: str | None) -> str:
    godot_bin = find_godot_binary(explicit_path)
    if not godot_bin:
        print(
            "Error: Godot 4 executable not found. Pass --godot-bin or set GODOT_BIN.",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return godot_bin


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "doctor":
        project_path = Path(args.project).resolve()
        godot_bin = find_godot_binary(args.godot_bin)
        version_str = get_godot_version_string(godot_bin) if godot_bin else None
        supported = is_supported_godot_version(parse_godot_version(version_str or ""))
        ffmpeg_bin = find_ffmpeg_binary()
        project_valid = (project_path / "project.godot").is_file()
        presets = [p.name for p in parse_export_presets(project_path)] if project_valid else []

        res = DoctorResult(
            godot_bin=godot_bin,
            godot_version=version_str,
            godot_supported=supported,
            ffmpeg_bin=ffmpeg_bin,
            project_valid=project_valid,
            export_presets=presets,
        )
        if args.as_json:
            print(json.dumps(res.to_dict(), indent=2))
        else:
            status_note = "OK" if res.godot_supported else "Requires 4.3+"
            preset_list = ", ".join(res.export_presets) if res.export_presets else "none"
            print(f"Godot binary : {res.godot_bin or 'NOT FOUND'}")
            print(f"Godot version: {res.godot_version or 'unknown'} ({status_note})")
            print(f"FFmpeg       : {res.ffmpeg_bin or 'NOT FOUND (optional, needed for MP4/GIF)'}")
            print(f"Project valid: {res.project_valid} ({project_path})")
            print(f"Export presets: {preset_list}")
        return 0 if res.ok else 1

    if args.command == "check":
        try:
            capture_times = parse_capture_times(args.capture_at)
            if capture_times and not args.no_headless:
                raise ValueError(
                    "Screenshot capture (--capture-at) requires a display window and cannot "
                    "run in headless mode. Pass --no-headless (and wrap with xvfb-run on "
                    "headless Linux)."
                )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2

        godot_bin = _require_godot(args.godot_bin)
        try:
            result = run_smoke_check(
                godot_bin,
                args.project,
                scene=args.scene,
                duration=args.duration,
                fps=args.fps,
                headless=not args.no_headless,
                preheat=not args.no_preheat,
                fail_on_warning=args.fail_on_warning,
                input_script=args.input_script,
                capture_at=capture_times or None,
                capture_dir=args.capture_dir,
            )
        except (FileNotFoundError, PlaybackScriptError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2

        write_reports(result, json_out=args.json_out, markdown_out=args.markdown_out)
        status = "PASSED" if result.passed else "FAILED"
        cap_suffix = (
            f" captures={len(result.captured_images)}" if result.captured_images else ""
        )
        print(
            f"[godot-qa] {status} | errors={result.error_count} warnings={result.warning_count} "
            f"exit={result.exit_code} duration={result.duration_seconds:.2f}s{cap_suffix}"
        )
        if args.github_annotations:
            for annotation in render_github_annotations(result, repo_root=Path.cwd()):
                print(annotation)
        return 0 if result.passed else 1

    if args.command == "record":
        godot_bin = _require_godot(args.godot_bin)
        result = record_movie(
            godot_bin,
            args.project,
            args.output,
            scene=args.scene,
            duration=args.duration,
            fps=args.fps,
            resolution=args.resolution,
            make_gif=args.gif,
            input_script=args.input_script,
            ffmpeg_bin=args.ffmpeg_bin,
        )
        print(json.dumps(result.to_dict(), indent=2))
        return 0 if result.success else 1

    if args.command == "export":
        godot_bin = _require_godot(args.godot_bin)
        result = run_gated_export(
            godot_bin,
            args.project,
            args.preset,
            args.output,
            debug=args.debug,
            skip_smoke=args.skip_smoke,
        )
        print(json.dumps(result.to_dict(), indent=2))
        return 0 if result.success else 1

    if args.command == "validate-script":
        try:
            script = load_playback_script(args.script)
        except (FileNotFoundError, PlaybackScriptError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        if args.as_json:
            print(json.dumps(script.to_dict(), indent=2))
        else:
            print(
                f"[godot-qa] Valid playback script v{script.version} | "
                f"steps={len(script.steps)} "
                f"estimated_duration={script.estimated_duration():.2f}s"
            )
        return 0

    if args.command == "visual-diff":
        try:
            diff_res = compare_pngs(
                args.baseline,
                args.current,
                threshold=args.threshold,
                channel_tolerance=args.channel_tolerance,
                diff_out=args.diff_out,
            )
        except (FileNotFoundError, VisualDiffError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2

        if args.json_out:
            out_p = Path(args.json_out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(
                json.dumps(diff_res.to_dict(), indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )

        status = "PASSED" if diff_res.passed else "FAILED"
        print(
            f"[godot-qa] {status} | changed={diff_res.changed_pixels}/{diff_res.total_pixels} "
            f"({diff_res.changed_ratio:.4%}) mean_delta={diff_res.mean_abs_delta:.2f} "
            f"threshold={diff_res.threshold:.4%}"
        )
        return 0 if diff_res.passed else 1

    if args.command == "suite":
        try:
            config = load_suite_config(args.config)
        except (FileNotFoundError, SuiteConfigError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2

        godot_bin = _require_godot(args.godot_bin)
        suite_result = run_suite(godot_bin, config)
        write_suite_reports(
            suite_result,
            json_out=args.json_out,
            markdown_out=args.markdown_out,
        )
        status = "PASSED" if suite_result.passed else "FAILED"
        print(
            f"[godot-qa] SUITE {status} | "
            f"passed={suite_result.passed_tests}/{suite_result.total_tests} "
            f"failed={suite_result.failed_tests} "
            f"duration={suite_result.duration_seconds:.2f}s"
        )
        return 0 if suite_result.passed else 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
