# godot-qa

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Godot 4.3+](https://img.shields.io/badge/Godot-4.3+-478cbf.svg)](https://godotengine.org/)

**Automated smoke testing, deterministic Movie Maker recording, and PR visual feedback CLI & GitHub Action for Godot 4.3+.**

Existing Godot CI tools focus on exporting binaries, leaving broken scenes, missing `.godot/` import caches, script errors, and UI regressions undetected until someone opens the build manually. `godot-qa` closes that loop—for both human indie developers and AI coding agents (such as Codex or Claude Code).

## Features

- **Auto Pre-heat (`--import`)**: Automatically pre-imports project assets in clean CI environments so headless runs and exports don't crash on missing `.godot/` caches.
- **Headless Smoke Testing**: Launches your main or target scene, parses `SCRIPT ERROR`, `ERROR:`, shader errors, and missing `ext_resource` logs into structured diagnostics, and fails CI on regressions.
- **Deterministic Recording (`--write-movie` + FFmpeg)**: Captures fixed-FPS gameplay clips without OBS or dropped frames, transcodes to lightweight MP4/GIF, and extracts keyframe thumbnails.
- **Gated Multi-Platform Export**: Reads `export_presets.cfg`, runs a smoke check gate first, and only exports release binaries when the project passes.
- **Structured Reports for Humans & AI Agents**: Outputs both GitHub-flavored Markdown (for PR comments) and machine-readable JSON (for automated triage and agent feedback loops).

## Quickstart

### 1. Install

```bash
pip install godot-qa
```

Or install from source:

```bash
git clone https://github.com/CNzxdehh/godot-qa.git
cd godot-qa
pip install -e ".[dev]"
```

### 2. Check your environment

```bash
godot-qa doctor --project ./examples/demo_project
```

### 3. Run a smoke test

```bash
godot-qa check --project ./examples/demo_project --duration 3 --markdown-out qa-report.md --json-out qa-report.json
```

### 4. Record deterministic gameplay footage

```bash
godot-qa record --project ./examples/demo_project --duration 5 --fps 30 --gif --output ./artifacts/demo.mp4
```

### 5. Run a gated export

```bash
godot-qa export --project ./path/to/game --preset "Windows Desktop" --output ./build/game.exe
```

## GitHub Action Usage

Add `.github/workflows/godot-qa.yml` to your Godot 4 repository:

```yaml
name: Godot QA

on:
  pull_request:
  push:
    branches: [main]

jobs:
  smoke-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Run godot-qa
        uses: CNzxdehh/godot-qa@v0.1.0
        with:
          project-path: "."
          duration: "4"
          fail-on-warning: "false"
```

## JSON Report Format (Agent-Friendly)

`godot-qa check --json-out qa-report.json` produces a stable JSON schema so CI scripts and coding agents can inspect exact error locations:

```json
{
  "passed": false,
  "project_dir": "./my_game",
  "scene": null,
  "godot_version": "4.3.stable.official",
  "exit_code": 0,
  "duration_seconds": 3.12,
  "error_count": 1,
  "warning_count": 0,
  "diagnostics": [
    {
      "level": "error",
      "category": "script_error",
      "message": "Invalid call. Nonexistent function 'move' in base 'Node2D'.",
      "source": "res://player.gd",
      "line": 42
    }
  ]
}
```

## Roadmap

- **v0.1.0**: Cross-platform Python CLI (`doctor`, `check`, `record`, `export`), Godot 4 log parser, Movie Maker + FFmpeg pipeline, GitHub Action.
- **v0.2.0**: Declarative input playback scripts (JSON/YAML) for automated UI button clicks and gameplay paths.
- **v0.3.0**: Visual regression diffing against baseline keyframes directly in PR comments.

## Contributing

Contributions, bug reports, and Godot version compatibility fixes are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) to get started.

## License

MIT License — see [LICENSE](LICENSE).
