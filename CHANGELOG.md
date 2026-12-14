# Changelog

All notable changes to `godot-qa` will be documented in this file.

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
