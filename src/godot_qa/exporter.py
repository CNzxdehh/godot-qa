"""export_presets.cfg parser and smoke-gated Godot 4 export runner."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from godot_qa.engine import validate_project_dir
from godot_qa.models import ExportPreset, ExportResult
from godot_qa.runner import run_smoke_check

_PRESET_HEADER_RE = re.compile(r"^\[preset\.(?P<idx>\d+)\]$")
_KV_RE = re.compile(r'^(?P<key>[a-zA-Z0-9_]+)\s*=\s*"(?P<val>.*)"$')


def parse_export_presets(project_dir: str | Path) -> list[ExportPreset]:
    """Parse preset definitions from Godot's export_presets.cfg."""
    cfg_path = Path(project_dir) / "export_presets.cfg"
    if not cfg_path.is_file():
        return []

    presets: list[ExportPreset] = []
    current_idx: int | None = None
    fields: dict[str, str] = {}

    def flush() -> None:
        if current_idx is not None and "name" in fields:
            presets.append(
                ExportPreset(
                    index=current_idx,
                    name=fields.get("name", ""),
                    platform=fields.get("platform", ""),
                    export_path=fields.get("export_path", ""),
                )
            )

    for raw_line in cfg_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        header = _PRESET_HEADER_RE.match(line)
        if header:
            flush()
            current_idx = int(header.group("idx"))
            fields = {}
            continue
        if line.startswith("[") and current_idx is not None:
            flush()
            current_idx = None
            fields = {}
            continue
        if current_idx is not None:
            kv = _KV_RE.match(line)
            if kv:
                fields[kv.group("key")] = kv.group("val")

    flush()
    return presets


def run_gated_export(
    godot_bin: str,
    project_dir: str | Path,
    preset_name: str,
    output_path: str | Path,
    *,
    debug: bool = False,
    skip_smoke: bool = False,
    smoke_duration: float = 3.0,
) -> ExportResult:
    """Optionally run a smoke check gate, then export the requested preset."""
    resolved_dir = validate_project_dir(project_dir)
    out_file = Path(output_path).resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)

    smoke_result = None
    if not skip_smoke:
        smoke_result = run_smoke_check(
            godot_bin,
            resolved_dir,
            duration=smoke_duration,
            headless=True,
            preheat=True,
        )
        if not smoke_result.passed:
            msg = (
                f"Export blocked by failed smoke check "
                f"({smoke_result.error_count} error(s))."
            )
            return ExportResult(
                success=False,
                preset_name=preset_name,
                output_path=str(out_file),
                smoke_check=smoke_result,
                exit_code=1,
                error_message=msg,
            )

    flag = "--export-debug" if debug else "--export-release"
    cmd = [godot_bin, "--headless", "--path", str(resolved_dir), flag, preset_name, str(out_file)]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "Godot export failed").strip()
        return ExportResult(
            success=False,
            preset_name=preset_name,
            output_path=str(out_file),
            smoke_check=smoke_result,
            exit_code=proc.returncode,
            error_message=err[-500:],
        )

    return ExportResult(
        success=True,
        preset_name=preset_name,
        output_path=str(out_file),
        smoke_check=smoke_result,
        exit_code=0,
    )
