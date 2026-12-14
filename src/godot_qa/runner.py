"""Pre-heat import and headless smoke test runner for Godot 4.3+."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

from godot_qa.engine import get_godot_version_string, validate_project_dir
from godot_qa.models import SmokeCheckResult
from godot_qa.parser import parse_godot_logs
from godot_qa.playback import temporary_gdscript_driver


def preheat_import(godot_bin: str, project_dir: Path, timeout: int = 120) -> tuple[int, str]:
    """Run `godot --headless --import` to build the .godot/ cache in clean CI environments."""
    cmd = [godot_bin, "--headless", "--path", str(project_dir), "--import"]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    combined = f"{proc.stdout or ''}\n{proc.stderr or ''}".strip()
    return proc.returncode, combined


def run_smoke_check(
    godot_bin: str,
    project_dir: str | Path,
    *,
    scene: str | None = None,
    duration: float = 4.0,
    fps: int = 30,
    headless: bool = True,
    preheat: bool = True,
    fail_on_warning: bool = False,
    input_script: str | Path | None = None,
    extra_args: list[str] | None = None,
) -> SmokeCheckResult:
    """Launch a Godot 4 project for a bounded smoke check and analyze diagnostics."""
    resolved_dir = validate_project_dir(project_dir)
    godot_version = get_godot_version_string(godot_bin)

    preheated = False
    if preheat:
        preheat_import(godot_bin, resolved_dir)
        preheated = True

    def _execute(cmd: list[str], hard_timeout: float) -> tuple[int, str, bool]:
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=hard_timeout,
                check=False,
            )
            stdout = proc.stdout or ""
            stderr = proc.stderr or ""
            return proc.returncode, f"{stdout}\n{stderr}".strip(), False
        except subprocess.TimeoutExpired as exc:
            out = (
                exc.stdout.decode("utf-8", errors="replace")
                if isinstance(exc.stdout, bytes)
                else (exc.stdout or "")
            )
            err = (
                exc.stderr.decode("utf-8", errors="replace")
                if isinstance(exc.stderr, bytes)
                else (exc.stderr or "")
            )
            return 124, f"{out}\n{err}".strip(), True

    frames = max(1, round(duration * fps))
    base_cmd = [godot_bin, "--path", str(resolved_dir)]
    if headless:
        base_cmd.append("--headless")
    base_cmd.extend(["--fixed-fps", str(fps), "--quit-after", str(frames)])

    start = time.monotonic()
    hard_timeout = max(20.0, duration * 4.0 + 15.0)

    if input_script is not None:
        with temporary_gdscript_driver(input_script, initial_scene=scene) as (driver_path, _):
            cmd = [*base_cmd, "--script", str(driver_path)]
            if extra_args:
                cmd.extend(extra_args)
            exit_code, combined_output, timed_out = _execute(cmd, hard_timeout)
    else:
        cmd = list(base_cmd)
        if scene:
            cmd.append(scene)
        if extra_args:
            cmd.extend(extra_args)
        exit_code, combined_output, timed_out = _execute(cmd, hard_timeout)

    elapsed = time.monotonic() - start
    diagnostics = parse_godot_logs(combined_output)

    has_errors = any(d.level == "error" for d in diagnostics)
    has_warnings = any(d.level == "warning" for d in diagnostics)
    passed = (
        not timed_out
        and exit_code == 0
        and not has_errors
        and (not fail_on_warning or not has_warnings)
    )

    excerpt_lines = combined_output.splitlines()[-40:]
    return SmokeCheckResult(
        passed=passed,
        project_dir=str(resolved_dir),
        scene=scene,
        godot_version=godot_version,
        exit_code=exit_code,
        duration_seconds=elapsed,
        preheated=preheated,
        timed_out=timed_out,
        diagnostics=diagnostics,
        raw_log_excerpt="\n".join(excerpt_lines),
    )
