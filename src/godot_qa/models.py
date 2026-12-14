"""Data models for godot-qa reports and command results."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class DiagnosticEntry:
    level: str  # "error" or "warning"
    category: str  # "script_error", "engine_error", "resource_error", "shader_error", "warning"
    message: str
    source: str | None = None
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SmokeCheckResult:
    passed: bool
    project_dir: str
    scene: str | None
    godot_version: str
    exit_code: int
    duration_seconds: float
    preheated: bool = False
    timed_out: bool = False
    diagnostics: list[DiagnosticEntry] = field(default_factory=list)
    raw_log_excerpt: str = ""
    captured_images: list[str] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for d in self.diagnostics if d.level == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for d in self.diagnostics if d.level == "warning")

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "project_dir": self.project_dir,
            "scene": self.scene,
            "godot_version": self.godot_version,
            "exit_code": self.exit_code,
            "duration_seconds": round(self.duration_seconds, 3),
            "preheated": self.preheated,
            "timed_out": self.timed_out,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "diagnostics": [d.to_dict() for d in self.diagnostics],
            "raw_log_excerpt": self.raw_log_excerpt,
            "captured_images": list(self.captured_images),
        }


@dataclass(slots=True)
class RecordResult:
    success: bool
    raw_movie_path: str
    mp4_path: str | None = None
    gif_path: str | None = None
    keyframe_path: str | None = None
    fps: int = 30
    frames: int = 0
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ExportPreset:
    index: int
    name: str
    platform: str
    export_path: str


@dataclass(slots=True)
class ExportResult:
    success: bool
    preset_name: str
    output_path: str
    smoke_check: SmokeCheckResult | None = None
    exit_code: int = 0
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "success": self.success,
            "preset_name": self.preset_name,
            "output_path": self.output_path,
            "exit_code": self.exit_code,
            "error_message": self.error_message,
            "smoke_check": self.smoke_check.to_dict() if self.smoke_check else None,
        }


@dataclass(slots=True)
class DoctorResult:
    godot_bin: str | None
    godot_version: str | None
    godot_supported: bool
    ffmpeg_bin: str | None
    project_valid: bool
    export_presets: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return bool(self.godot_bin and self.godot_supported and self.project_valid)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["ok"] = self.ok
        return data


@dataclass(slots=True)
class VisualDiffResult:
    passed: bool
    baseline_path: str
    current_path: str
    diff_path: str | None
    width: int
    height: int
    total_pixels: int
    changed_pixels: int
    changed_ratio: float
    mean_abs_delta: float
    threshold: float
    channel_tolerance: int
    baseline_sha256: str
    current_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "baseline_path": self.baseline_path,
            "current_path": self.current_path,
            "diff_path": self.diff_path,
            "width": self.width,
            "height": self.height,
            "total_pixels": self.total_pixels,
            "changed_pixels": self.changed_pixels,
            "changed_ratio": round(self.changed_ratio, 6),
            "mean_abs_delta": round(self.mean_abs_delta, 4),
            "threshold": self.threshold,
            "channel_tolerance": self.channel_tolerance,
            "baseline_sha256": self.baseline_sha256,
            "current_sha256": self.current_sha256,
        }
