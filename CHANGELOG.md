# Changelog

All notable changes to `godot-qa` will be documented in this file.

## [1.0.0] - 2026-12-15

### Added
- Real Godot `4.8-stable` compatibility verification in `.github/workflows/ci.yml` on `ubuntu-latest` (auto-download, official `SHA512-SUMS.txt` verification, `check` with JSON input playback, and `godot-qa.json` suite execution) alongside existing `4.3-stable` Ubuntu and Windows integration tests.
- Unit test for Godot `4.8.stable` version parsing and support in `tests/test_engine.py`.
- Supported & Tested Godot Versions section in `README.md` documenting `4.3+` support and CI-verified `4.3-stable` / `4.8-stable` coverage.

### Changed
- Promoted package version to `1.0.0` and updated PyPI classifier in `pyproject.toml` to `Development Status :: 5 - Production/Stable` while keeping `action.yml` default `godot-version: "4.3-stable"` and zero runtime dependencies.
- Updated `README.md` installation/Action tags to `v1.0.0` and separated maintainer-configured PyPI Trusted Publishing and GitHub Marketplace listing from the `v1.0.0` milestone.

## [0.9.0] - 2026-12-15

### Added
- Integrated automated screenshot capture into `action.yml` via `capture-at`, `capture-dir`, and `capture-artifact-name` inputs (plus `capture-dir` output). When `capture-at` is set, the Action runs `godot-qa check --no-headless` (automatically wrapping with `xvfb-run` on Linux and installing `xvfb` if needed), uploads captured PNGs via `actions/upload-artifact@v4`, and supports running `visual-diff` against the newly captured `current-image` in the same Action call.
- Automatic Linux `xvfb-run` detection for `suite-config` mode when the suite JSON configures `headless: false` or `capture_at`, while keeping headless checks and default headless suites unchanged.
- Real end-to-end Ubuntu CI integration tests in `.github/workflows/ci.yml` covering single-call Action capture-to-visual-diff and auto-`xvfb-run` suite capture, plus Action wiring unit test in `tests/test_suite.py`.

## [0.8.0] - 2026-12-15

### Added
- Automated keyframe screenshot capture for `godot-qa check` (`--capture-at`, `--capture-dir`) and `godot-qa suite` (`capture_at`, `capture_dir` in `godot-qa.json` defaults or per-test entries) using Godot's `SceneTree` `RenderingServer.frame_post_draw` + `root.get_texture().get_image().save_png()`.
- Explicit fail-fast headless guard: requesting screenshot capture without `--no-headless` (or `"headless": false` in `godot-qa.json`) exits with a clear error instead of hanging or producing blank images; missing expected PNGs are surfaced as `capture_error` diagnostics.
- `captured_images` field in `SmokeCheckResult` and `SuiteCaseResult` JSON reports, plus a `### Captured Screenshots` section in suite Markdown reports.
- Capture runs use Godot's `Dummy` audio driver to avoid audio-device startup errors in windowed CI/xvfb environments.
- Real Godot 4.3-stable non-black PNG capture verification under `xvfb-run` on `ubuntu-latest` in `.github/workflows/ci.yml` (preserving default headless CI checks on Ubuntu and Windows) and unit tests in `tests/test_playback.py`, `tests/test_cli.py`, and `tests/test_suite.py`.

## [0.7.0] - 2026-12-15

### Added
- Integrated `godot-qa suite` into `action.yml` via `suite-config` and `suite-artifact-name` inputs, running batch multi-scene suites when `suite-config` is set (skipping single-scene `check`/`visual-diff` steps) while keeping existing single-scene and visual-diff behavior unchanged when omitted.
- Automatic artifact upload of suite JSON and Markdown reports via `actions/upload-artifact@v4`, and mode-aware sticky PR comments using `<!-- godot-qa-suite-report -->` in suite mode vs `<!-- godot-qa-report -->` in single-check mode.
- End-to-end Action `suite-config` integration test on both `ubuntu-latest` and `windows-latest` in `.github/workflows/ci.yml` plus Action wiring unit test in `tests/test_suite.py`.

## [0.6.0] - 2026-12-15

### Added
- Multi-scene test suite runner (`godot-qa suite --config godot-qa.json`) and pure-stdlib `src/godot_qa/suite.py` engine supporting global defaults, per-test scene/playback/warning overrides, optional per-test visual regression comparison, single-pass project pre-heating, and aggregated JSON/Markdown reports.
- Example multi-scene demo (`examples/demo_project/secondary.tscn`, `secondary.gd`, and `godot-qa.json`) verified against real Godot 4.3-stable on both Ubuntu and Windows in `.github/workflows/ci.yml`.
- Unit tests (`tests/test_suite.py`) covering config validation, batch execution, partial failure, optional visual diffing, report aggregation, and CLI exit codes.
- Clear suite config validation errors for non-integer FPS, out-of-range visual thresholds/tolerances, missing input scripts, and missing image files.

## [0.5.0] - 2026-12-15

### Added
- Integrated optional `visual-diff` support into `action.yml` (`baseline-image`, `current-image`, `visual-threshold`, `visual-channel-tolerance`, `visual-json-out`, `visual-diff-out`, `visual-artifact-name`, plus `visual-passed`, `visual-report-json`, and `visual-diff-image` outputs) while keeping existing behavior unchanged when no images are supplied.
- Automatic upload of visual diff PNG and JSON reports via `actions/upload-artifact@v4`, and automatic inclusion of a Visual Regression Check summary table with workflow artifacts link in the sticky PR Markdown comment (`render_visual_diff_markdown` / `append_visual_diff_markdown` in `src/godot_qa/reporter.py`).
- End-to-end Action visual-diff integration test on both `ubuntu-latest` and `windows-latest` in `.github/workflows/ci.yml`.
- Unit tests for visual diff Markdown rendering and report appending in `tests/test_reporter.py`.

## [0.4.0] - 2026-12-15

### Added
- Pure-stdlib `godot-qa visual-diff` CLI subcommand and `src/godot_qa/visual_diff.py` engine for comparing 8-bit non-interlaced RGB/RGBA PNG images with zero runtime dependencies.
- Visual regression metrics (`VisualDiffResult` in `src/godot_qa/models.py`): `changed_pixels`, `total_pixels`, `changed_ratio`, `mean_abs_delta`, SHA-256 digests, configurable `--threshold` and `--channel-tolerance`, optional `--json-out`, and `--diff-out` PNG generation (highlighting changed pixels and dimming unchanged regions).
- Unit tests (`tests/test_visual_diff.py` and `tests/test_cli.py`) using stdlib-generated PNG fixtures covering identical images, changed pixels, threshold pass/fail, RGBA alpha deltas, scanline filters, and corrupted/unsupported PNG inputs.

## [0.3.1] - 2026-12-14

### Added
- SHA512 integrity verification for auto-downloaded Godot archives in `action.yml` against official `SHA512-SUMS.txt` (`verify-checksum: "true"` by default, fail-closed on mismatch or missing checksum file; explicit opt-out via `verify-checksum: "false"` or `godot-bin`), backed by stdlib-only `src/godot_qa/checksum.py`.
- Optional `--github-annotations` CLI flag on `godot-qa check` (and `github-annotations` Action input defaulting to `"auto"`, auto-enabled on `pull_request` events) to emit `::error` / `::warning` workflow annotations with repo-relative file paths and line numbers while keeping default CLI output unchanged.
- Windows + Ubuntu real Godot 4.3-stable integration test matrix in `.github/workflows/ci.yml` covering auto-download, SHA512 verification, headless `check`, and declarative JSON `input-script` playback.
- Unit tests for SHA512 verification (`tests/test_checksum.py`), GitHub Actions annotations (`tests/test_reporter.py`), and `--github-annotations` CLI behavior (`tests/test_cli.py`).

### Fixed
- Hardened `action.yml` and `.github/workflows/ci.yml` for Windows Git Bash compatibility by passing Action inputs via environment variables, performing archive download/verification/extraction with Python stdlib (`urllib`, `hashlib`, `zipfile`), invoking `python -m godot_qa.cli`, and setting explicit `shell: bash` on CI verification steps.
- Updated `README.md` Action example to demonstrate `input-script`, `verify-checksum`, and `github-annotations`.

## [0.3.0] - 2026-12-14

### Added
- Declarative JSON input playback scripts (schema `version: 1`, JSON-only with zero runtime dependencies) supporting `wait`, `key_down`, `key_up`, `key_press`, `mouse_click`, and `change_scene`.
- Cross-platform Godot 4.3+ `SceneTree` GDScript playback driver (`src/godot_qa/playback.py`) dispatching events via `Input.parse_input_event` without OS-specific GUI automation hooks.
- `--input-script` CLI option on `godot-qa check` and `godot-qa record`, plus `godot-qa validate-script` for offline script validation.
- Optional `input-script` input in `action.yml`.
- Example playback script (`examples/demo_project/playback.json`), unit tests (`tests/test_playback.py`), and real Godot 4.3-stable playback integration check in CI.

## [0.2.0] - 2026-12-14

### Added
- Automatic Godot 4.3+ binary download and caching (`godot-version` input) in `action.yml` for clean Linux and Windows GitHub Actions runners.
- Sticky PR Markdown report comment posting/updating (`post-pr-comment` input) in `action.yml` via `actions/github-script@v7`.
- Real Godot 4.3-stable headless integration test job in `.github/workflows/ci.yml` exercising `action.yml`, `--import` pre-heat, and report verification against `examples/demo_project`.
- Dedicated `lint` job running `ruff check src tests` in CI.
- OIDC PyPI Trusted Publishing job (`publish-pypi`, gated by `vars.ENABLE_PYPI_PUBLISH == 'true'`) in `.github/workflows/release.yml`.
- Expanded unit tests covering `runner.py`, `recorder.py`, `exporter.py`, and CLI version/export paths.

### Fixed
- Resolved all Ruff lint warnings (`PIE810` in `parser.py` and `RUF046` in `runner.py` and `recorder.py`).
- Updated `pyproject.toml` to PEP 639 license metadata (`license = "MIT"`, `license-files = ["LICENSE"]`) to eliminate setuptools deprecation warnings.
- Decoded captured Godot and FFmpeg output as UTF-8 with replacement so smoke checks do not crash on Windows or other non-UTF-8 locales.
- Aligned `README.md` install instructions and feature descriptions with verified `v0.2.0` capabilities.

## [0.1.0] - 2026-12-13

### Added
- Initial release of `godot-qa` CLI (`doctor`, `check`, `record`, `export`).
- Cross-platform Godot 4.3+ executable detection and version validation.
- Automatic `--import` pre-heat step to prevent missing `.godot/` cache failures in CI.
- Structured Godot 4 stderr/stdout diagnostic parser for script, engine, shader, and resource errors.
- Deterministic Movie Maker (`--write-movie`) recording pipeline with FFmpeg MP4/GIF transcoding and keyframe extraction.
- Gated export runner with `export_presets.cfg` preset discovery.
- Markdown (PR-ready) and JSON (agent-ready) report generators.
- Composite GitHub Action (`action.yml`) and minimal Godot 4 example project.
