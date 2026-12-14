"""Multi-scene test suite loader, batch runner, and report generators."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from godot_qa.models import SmokeCheckResult, VisualDiffResult
from godot_qa.playback import parse_capture_times
from godot_qa.runner import run_smoke_check
from godot_qa.visual_diff import VisualDiffError, compare_pngs

SUPPORTED_SUITE_VERSION = 1


class SuiteConfigError(ValueError):
    """Raised when a godot-qa.json suite configuration is invalid."""


@dataclass(slots=True)
class SuiteTestCase:
    name: str
    scene: str | None = None
    duration: float = 2.0
    fps: int = 30
    headless: bool = True
    fail_on_warning: bool = False
    input_script: str | None = None
    baseline_image: str | None = None
    current_image: str | None = None
    diff_out: str | None = None
    visual_threshold: float = 0.0
    visual_channel_tolerance: int = 0
    capture_at: list[float] = field(default_factory=list)
    capture_dir: str | None = None


@dataclass(slots=True)
class SuiteConfig:
    version: int
    config_path: str
    project_path: str
    preheat: bool
    tests: list[SuiteTestCase]


@dataclass(slots=True)
class SuiteCaseResult:
    name: str
    passed: bool
    smoke: SmokeCheckResult
    visual: VisualDiffResult | None = None
    visual_error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "passed": self.passed,
            "smoke": self.smoke.to_dict(),
            "visual": self.visual.to_dict() if self.visual else None,
            "visual_error": self.visual_error,
            "captured_images": list(self.smoke.captured_images),
        }


@dataclass(slots=True)
class SuiteResult:
    passed: bool
    config_path: str
    project_path: str
    duration_seconds: float
    results: list[SuiteCaseResult] = field(default_factory=list)

    @property
    def total_tests(self) -> int:
        return len(self.results)

    @property
    def passed_tests(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def failed_tests(self) -> int:
        return self.total_tests - self.passed_tests

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "config_path": self.config_path,
            "project_path": self.project_path,
            "duration_seconds": round(self.duration_seconds, 3),
            "total_tests": self.total_tests,
            "passed_tests": self.passed_tests,
            "failed_tests": self.failed_tests,
            "results": [r.to_dict() for r in self.results],
        }


def _resolve_opt_path(base_dir: Path, raw: Any, field_name: str) -> str | None:
    if raw is None or raw == "":
        return None
    if not isinstance(raw, str):
        raise SuiteConfigError(f"'{field_name}' must be a string path.")
    p = Path(raw)
    return str(p if p.is_absolute() else (base_dir / p).resolve())


def _require_bool(val: Any, field_name: str) -> bool:
    if not isinstance(val, bool):
        raise SuiteConfigError(f"'{field_name}' must be a boolean.")
    return val


def _require_pos_number(val: Any, field_name: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or val <= 0:
        raise SuiteConfigError(f"'{field_name}' must be a positive number.")
    return float(val)


def _require_positive_int(val: Any, field_name: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
        raise SuiteConfigError(f"'{field_name}' must be a positive integer.")
    return val


def _require_visual_threshold(val: Any, field_name: str) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise SuiteConfigError(f"'{field_name}' must be a number between 0.0 and 1.0.")
    threshold = float(val)
    if not 0.0 <= threshold <= 1.0:
        raise SuiteConfigError(f"'{field_name}' must be a number between 0.0 and 1.0.")
    return threshold


def _require_channel_tolerance(val: Any, field_name: str) -> int:
    if isinstance(val, bool) or not isinstance(val, int) or not 0 <= val <= 255:
        raise SuiteConfigError(f"'{field_name}' must be an integer between 0 and 255.")
    return val


def load_suite_config(config_path: str | Path) -> SuiteConfig:
    """Load and validate a godot-qa.json multi-scene test suite file."""
    cfg_p = Path(config_path).resolve()
    if not cfg_p.is_file():
        raise FileNotFoundError(f"Suite config not found: {cfg_p}")
    try:
        raw = json.loads(cfg_p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SuiteConfigError(f"Invalid JSON in {cfg_p.name}: {exc}") from exc
    if not isinstance(raw, dict):
        raise SuiteConfigError("Suite config root must be a JSON object.")

    version = raw.get("version", SUPPORTED_SUITE_VERSION)
    if isinstance(version, bool) or version != SUPPORTED_SUITE_VERSION:
        raise SuiteConfigError(f"Unsupported suite version: {version!r} (expected 1).")

    base_dir = cfg_p.parent
    project_raw = raw.get("project_path", ".")
    if not isinstance(project_raw, str) or not project_raw.strip():
        raise SuiteConfigError("'project_path' must be a non-empty string.")
    proj_p = Path(project_raw)
    project_path = str(proj_p if proj_p.is_absolute() else (base_dir / proj_p).resolve())

    defaults = raw.get("defaults", {})
    if not isinstance(defaults, dict):
        raise SuiteConfigError("'defaults' must be a JSON object.")
    def_duration = _require_pos_number(defaults.get("duration", 2.0), "defaults.duration")
    def_fps = _require_positive_int(defaults.get("fps", 30), "defaults.fps")
    def_headless = _require_bool(defaults.get("headless", True), "defaults.headless")
    def_preheat = _require_bool(defaults.get("preheat", True), "defaults.preheat")
    def_fail_warn = _require_bool(
        defaults.get("fail_on_warning", False), "defaults.fail_on_warning"
    )
    def_vthresh = _require_visual_threshold(
        defaults.get("visual_threshold", 0.0), "defaults.visual_threshold"
    )
    def_vtol = _require_channel_tolerance(
        defaults.get("visual_channel_tolerance", 0), "defaults.visual_channel_tolerance"
    )
    def_cap_dir = _resolve_opt_path(base_dir, defaults.get("capture_dir"), "defaults.capture_dir")
    try:
        def_cap_at = parse_capture_times(defaults.get("capture_at"))
    except ValueError as exc:
        raise SuiteConfigError(f"Invalid 'defaults.capture_at': {exc}") from exc

    raw_tests = raw.get("tests")
    if not isinstance(raw_tests, list) or not raw_tests:
        raise SuiteConfigError("'tests' must be a non-empty JSON array.")

    seen_names: set[str] = set()
    cases: list[SuiteTestCase] = []
    for idx, item in enumerate(raw_tests):
        if not isinstance(item, dict):
            raise SuiteConfigError(f"tests[{idx}] must be a JSON object.")
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise SuiteConfigError(f"tests[{idx}].name must be a non-empty string.")
        name = name.strip()
        if name in seen_names:
            raise SuiteConfigError(f"Duplicate test name in suite: '{name}'.")
        seen_names.add(name)

        scene = item.get("scene")
        if scene is not None and (not isinstance(scene, str) or not scene.strip()):
            raise SuiteConfigError(f"tests[{idx}].scene must be a non-empty string or null.")

        base_img = _resolve_opt_path(base_dir, item.get("baseline_image"), "baseline_image")
        curr_img = _resolve_opt_path(base_dir, item.get("current_image"), "current_image")
        if bool(base_img) != bool(curr_img):
            raise SuiteConfigError(
                f"Test '{name}' must specify both 'baseline_image' and 'current_image' together."
            )
        input_script = _resolve_opt_path(base_dir, item.get("input_script"), "input_script")
        if input_script and not Path(input_script).is_file():
            raise SuiteConfigError(
                f"Test '{name}': input_script file not found: {input_script}"
            )
        for label, image_path in (
            ("baseline_image", base_img),
            ("current_image", curr_img),
        ):
            if image_path and not Path(image_path).is_file():
                raise SuiteConfigError(
                    f"Test '{name}': {label} file not found: {image_path}"
                )

        case_headless = _require_bool(item.get("headless", def_headless), "headless")
        raw_cap_at = item.get("capture_at") if "capture_at" in item else def_cap_at
        try:
            case_cap_at = parse_capture_times(raw_cap_at)
        except ValueError as exc:
            raise SuiteConfigError(f"Test '{name}': invalid 'capture_at': {exc}") from exc
        if case_cap_at and case_headless:
            raise SuiteConfigError(
                f"Test '{name}': capture_at requires 'headless': false "
                "(Godot headless mode cannot capture viewport screenshots)."
            )
        case_cap_dir = (
            _resolve_opt_path(base_dir, item.get("capture_dir"), "capture_dir")
            if "capture_dir" in item
            else def_cap_dir
        )

        cases.append(
            SuiteTestCase(
                name=name,
                scene=scene.strip() if isinstance(scene, str) else None,
                duration=_require_pos_number(item.get("duration", def_duration), "duration"),
                fps=_require_positive_int(item.get("fps", def_fps), "fps"),
                headless=case_headless,
                fail_on_warning=_require_bool(
                    item.get("fail_on_warning", def_fail_warn), "fail_on_warning"
                ),
                input_script=input_script,
                baseline_image=base_img,
                current_image=curr_img,
                diff_out=_resolve_opt_path(base_dir, item.get("diff_out"), "diff_out"),
                visual_threshold=_require_visual_threshold(
                    item.get("visual_threshold", def_vthresh), "visual_threshold"
                ),
                visual_channel_tolerance=_require_channel_tolerance(
                    item.get("visual_channel_tolerance", def_vtol),
                    "visual_channel_tolerance",
                ),
                capture_at=case_cap_at,
                capture_dir=case_cap_dir,
            )
        )

    return SuiteConfig(
        version=version,
        config_path=str(cfg_p),
        project_path=project_path,
        preheat=def_preheat,
        tests=cases,
    )


def run_suite(godot_bin: str, config_or_path: str | Path | SuiteConfig) -> SuiteResult:
    """Execute all test cases defined in a godot-qa.json suite."""
    cfg = (
        config_or_path
        if isinstance(config_or_path, SuiteConfig)
        else load_suite_config(config_or_path)
    )
    start = time.monotonic()
    results: list[SuiteCaseResult] = []

    for idx, case in enumerate(cfg.tests):
        smoke = run_smoke_check(
            godot_bin,
            cfg.project_path,
            scene=case.scene,
            duration=case.duration,
            fps=case.fps,
            headless=case.headless,
            preheat=cfg.preheat and idx == 0,
            fail_on_warning=case.fail_on_warning,
            input_script=case.input_script,
            capture_at=case.capture_at or None,
            capture_dir=case.capture_dir,
            capture_prefix=case.name,
        )
        visual: VisualDiffResult | None = None
        visual_error: str | None = None
        visual_ok = True
        if case.baseline_image and case.current_image:
            try:
                visual = compare_pngs(
                    case.baseline_image,
                    case.current_image,
                    threshold=case.visual_threshold,
                    channel_tolerance=case.visual_channel_tolerance,
                    diff_out=case.diff_out,
                )
                visual_ok = visual.passed
            except (FileNotFoundError, VisualDiffError) as exc:
                visual_error = str(exc)
                visual_ok = False

        results.append(
            SuiteCaseResult(
                name=case.name,
                passed=smoke.passed and visual_ok,
                smoke=smoke,
                visual=visual,
                visual_error=visual_error,
            )
        )

    elapsed = time.monotonic() - start
    return SuiteResult(
        passed=all(r.passed for r in results),
        config_path=cfg.config_path,
        project_path=cfg.project_path,
        duration_seconds=elapsed,
        results=results,
    )


def render_suite_json(result: SuiteResult) -> str:
    """Render a formatted JSON summary for a suite run."""
    return json.dumps(result.to_dict(), indent=2, ensure_ascii=False) + "\n"


def render_suite_markdown(result: SuiteResult) -> str:
    """Render a PR-ready Markdown summary for a multi-scene suite run."""
    status = "PASSED" if result.passed else "FAILED"
    lines = [
        "<!-- godot-qa-suite-report -->",
        f"## godot-qa Suite: {status} ({result.passed_tests}/{result.total_tests} passed)",
        "",
        "| Test | Scene | Smoke | Errors/Warnings | Visual | Status |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for item in result.results:
        scene_lbl = f"`{item.smoke.scene or 'main scene'}`"
        smoke_lbl = "PASS" if item.smoke.passed else "FAIL"
        ew_lbl = f"`{item.smoke.error_count}/{item.smoke.warning_count}`"
        if item.visual_error:
            vis_lbl = f"ERR ({item.visual_error})"
        elif item.visual:
            vstat = "PASS" if item.visual.passed else "FAIL"
            vis_lbl = f"{vstat} (`{item.visual.changed_ratio:.2%}`)"
        else:
            vis_lbl = "-"
        row_stat = "PASSED" if item.passed else "FAILED"
        lines.append(
            f"| `{item.name}` | {scene_lbl} | {smoke_lbl} | {ew_lbl} | {vis_lbl} | **{row_stat}** |"
        )
    captured_rows = [item for item in result.results if item.smoke.captured_images]
    if captured_rows:
        lines.extend(["", "### Captured Screenshots", ""])
        for item in captured_rows:
            joined = ", ".join(f"`{Path(p).name}`" for p in item.smoke.captured_images)
            lines.append(f"- `{item.name}`: {joined}")
    lines.append("")
    return "\n".join(lines)


def write_suite_reports(
    result: SuiteResult,
    *,
    json_out: str | Path | None = None,
    markdown_out: str | Path | None = None,
) -> None:
    """Persist suite JSON and/or Markdown reports to disk."""
    if json_out:
        p = Path(json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(render_suite_json(result), encoding="utf-8")
    if markdown_out:
        p = Path(markdown_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(render_suite_markdown(result), encoding="utf-8")
