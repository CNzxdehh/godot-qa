# Changelog

All notable changes to `godot-qa` will be documented in this file.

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
