# godot-qa

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Godot 4.3+](https://img.shields.io/badge/Godot-4.3+-478cbf.svg)](https://godotengine.org/)

**Automated smoke testing, deterministic Movie Maker recording, and PR report feedback CLI & GitHub Action for Godot 4.3+.**

Existing Godot CI tools focus on exporting binaries, leaving broken scenes, missing `.godot/` import caches, script errors, and runtime regressions undetected until someone opens the build manually. `godot-qa` closes that loop—for both human indie developers and AI coding agents (such as Codex or Claude Code).

## Features

- **Zero-Setup GitHub Action with SHA512 Verification**: Automatically downloads, verifies against Godot's official `SHA512-SUMS.txt`, and caches the requested Godot 4.3+ binary (`godot-version: "4.3-stable"`) on Linux and Windows runners, or uses your own `godot-bin`.
- **Auto Pre-heat (`--import`)**: Automatically pre-imports project assets in clean CI environments so headless runs and exports do not crash on missing `.godot/` caches.
- **Headless Smoke Testing**: Launches your main or target scene, parses `SCRIPT ERROR`, `ERROR:`, shader errors, and missing `ext_resource` logs into structured diagnostics, and fails CI on regressions.
- **Sticky PR Comments & Inline Annotations**: Automatically posts or updates a Markdown diagnostic summary comment on pull requests (`post-pr-comment: "true"`) and emits inline GitHub Actions annotations (`::error` / `::warning`) via `--github-annotations` (auto-enabled on PRs).
- **Deterministic Recording (`--write-movie` + FFmpeg)**: Local/GPU or virtual-display CLI workflow that captures fixed-FPS gameplay clips without OBS, transcodes to MP4/GIF, and extracts keyframe thumbnails.
- **Visual Regression Diffing & Keyframe Capture (CLI + GitHub Action)**: Pure-stdlib 8-bit RGB/RGBA PNG comparison (`visual-diff`) plus automated timed PNG screenshot capture (`--capture-at` / `--capture-dir` in CLI, `capture-at` / `capture-dir` in `action.yml` with automatic Linux `xvfb-run`, and `capture_at` / `capture_dir` in `godot-qa.json` suites) supporting end-to-end capture-to-visual-diff in a single Action step.
- **Multi-Scene Test Suites (CLI + GitHub Action)**: Run batch smoke checks, input playback scripts, and optional per-test visual diffs from a single `godot-qa.json` config via `godot-qa suite` or the `suite-config` Action input, uploading aggregated JSON/Markdown reports and posting dedicated sticky PR comments.
- **Declarative JSON Input Playback**: Replay timed keyboard, mouse click, wait, and scene-change steps via `--input-script` (JSON-only, zero runtime dependencies) using Godot's built-in `Input.parse_input_event` across Linux, Windows, and macOS.
- **Gated Multi-Platform Export**: Reads `export_presets.cfg`, runs a smoke check gate first, and only exports release binaries when the project passes.
- **Structured Reports for Humans & AI Agents**: Outputs both GitHub-flavored Markdown (for PR comments) and machine-readable JSON (for automated triage and agent feedback loops).

## Quickstart

### 1. Install

Install directly from GitHub:

```bash
pip install "git+https://github.com/CNzxdehh/godot-qa.git@v1.0.0"
```

Once published to PyPI:

```bash
pip install godot-qa
```

Or install locally for development:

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

Pass `--github-annotations` in CI to also emit `::error file=...,line=...::message` and `::warning` workflow annotations (omitting it keeps the CLI output unchanged).

To capture timed PNG screenshots during a windowed run (or under `xvfb-run` on headless Linux), add `--no-headless --capture-at` and `--capture-dir`:

```bash
# On headless Linux CI, prefix with: xvfb-run -a
godot-qa check --project ./examples/demo_project --no-headless --duration 2 --capture-at 0.2,1.0 --capture-dir ./artifacts/screens
```

*Display requirement: Godot 4.3 `--headless` mode does not render viewport frames and hangs on `frame_post_draw`. Requesting `--capture-at` (or `capture_at` in `godot-qa.json`) while headless fails fast with an explicit error prompting for `--no-headless` (`"headless": false`). On Windows, run `--no-headless` directly in a desktop session; on headless Linux, wrap with `xvfb-run -a`. Capture also works together with `--input-script` during playback, and capture runs use Godot's Dummy audio driver to avoid audio-device startup errors in CI.*

### 4. Record deterministic gameplay footage (local / display runner)

```bash
godot-qa record --project ./examples/demo_project --duration 5 --fps 30 --gif --output ./artifacts/demo.mp4
```

*Note: Godot's `--write-movie` requires a display or virtual framebuffer (e.g. `xvfb-run` on Linux). Headless CI smoke checks (`godot-qa check`) run without a display.*

### 5. Compare keyframe screenshots (`visual-diff`)

```bash
godot-qa visual-diff --baseline ./baseline.png --current ./current.png --threshold 0.01 --diff-out ./diff.png --json-out ./visual-diff.json
```

### 6. Run a multi-scene test suite (`godot-qa.json`)

```bash
godot-qa suite --config ./examples/demo_project/godot-qa.json --json-out suite-report.json --markdown-out suite-report.md
```

### 7. Run a gated export

```bash
godot-qa export --project ./path/to/game --preset "Windows Desktop" --output ./build/game.exe
```

## GitHub Action Usage

Works out of the box on clean `ubuntu-latest` and `windows-latest` runners—no manual Godot installation step required:

```yaml
name: Godot QA

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read
  pull-requests: write

jobs:
  smoke-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Run godot-qa
        uses: CNzxdehh/godot-qa@v1.0.0
        with:
          project-path: "."
          godot-version: "4.3-stable"
          duration: "4"
          # Optional: run a multi-scene test suite (skips single-scene check and visual-diff)
          # suite-config: "./examples/demo_project/godot-qa.json"
          # Optional: path to a JSON input playback script in your repository
          # input-script: "./test/playback.json"
          # Optional: capture timed PNGs (uses --no-headless + auto xvfb-run on Linux)
          # capture-at: "0.3,1.0"
          # capture-dir: "./artifacts/screens"
          # capture-artifact-name: "godot-qa-captures"
          # Optional: compare a captured frame against a baseline in the same Action call
          # baseline-image: "./tests/baseline.png"
          # current-image: "./artifacts/screens/capture_01_000300ms.png"
          # visual-threshold: "0.01"
          verify-checksum: "true"
          github-annotations: "auto"
          fail-on-warning: "false"
          post-pr-comment: "true"
```

When `capture-at` is provided (without `suite-config`), the Action runs `godot-qa check --no-headless --capture-at ... --capture-dir ...` (automatically wrapping with `xvfb-run` on Linux), uploads the captured PNGs via `actions/upload-artifact@v4` (under `capture-artifact-name`), and then runs `visual-diff` if `baseline-image` and `current-image` are also set (so `current-image` can point directly to the deterministic captured filename such as `<capture-dir>/capture_01_000300ms.png`). When `capture-at` is omitted, headless check behavior is unchanged.

When `suite-config` is provided, the Action runs `godot-qa suite` instead of the single-scene `check` and `visual-diff` steps (automatically wrapping with `xvfb-run` on Linux if the suite config requests `headless: false` or `capture_at`), uploads the aggregated JSON and Markdown reports via `actions/upload-artifact@v4` (under `suite-artifact-name`), posts or updates a dedicated sticky PR comment keyed by `<!-- godot-qa-suite-report -->`, and uses the suite result as the workflow status.

When `suite-config` is omitted and `baseline-image` / `current-image` are provided, the Action runs `visual-diff`, uploads the diff PNG and JSON report via `actions/upload-artifact@v4` (under `visual-artifact-name`), appends a Visual Regression Check summary with a link to the workflow run artifacts page to the sticky PR comment (`<!-- godot-qa-report -->`), and fails the job if the threshold is exceeded. When both image inputs are omitted, visual diffing is skipped completely.

### Checksum Verification Policy

When `godot-bin` is not provided, `action.yml` downloads the requested Godot release archive and verifies its SHA512 digest against Godot's official `SHA512-SUMS.txt` (`verify-checksum: "true"` by default). If the digest mismatches, the archive is deleted and the workflow fails immediately.

If you target a custom or pre-release tag that does not publish `SHA512-SUMS.txt`, verification fails closed by default. To proceed explicitly for such builds, either pass your own pre-installed `godot-bin` or set `verify-checksum: "false"` (which emits a warning annotation before extracting).

## Visual Regression Diffing (CLI & Action)

`godot-qa visual-diff` compares two 8-bit non-interlaced RGB or RGBA PNG images using pure Python standard library (`zlib`, `struct`, `hashlib`) with zero third-party dependencies:

- `--baseline` / `--current`: Paths to the two PNG files to compare (dimensions must match; 16-bit, palette, grayscale, or interlaced PNGs fail with a clear error).
- `--threshold`: Maximum allowed `changed_ratio` (`0.0` to `1.0`, default `0.0`).
- `--channel-tolerance`: Per-channel delta (`0` to `255`, default `0`) ignored before counting a pixel as changed.
- `--diff-out`: Optional PNG output highlighting changed pixels in magenta-red while dimming unchanged pixels.
- `--json-out`: Optional structured JSON report containing `passed`, `width`, `height`, `total_pixels`, `changed_pixels`, `changed_ratio`, `mean_abs_delta`, `baseline_sha256`, and `current_sha256`.

`visual-diff` exits with 0 when the changed ratio is within `--threshold`, 1 when the threshold is exceeded, and 2 for missing or invalid input files.

## Declarative JSON Input Playback

`godot-qa` supports **JSON-only** playback scripts (no YAML runtime dependency) to inject deterministic timed inputs into Godot 4.3+ without OS-level GUI hooks. When `--input-script` is omitted, `godot-qa check` and `godot-qa record` keep their standard behavior unchanged.

Supported actions (`version: 1`):

- `wait`: `{"action": "wait", "seconds": 0.5}`
- `key_down` / `key_up`: `{"action": "key_down", "key": "W"}`
- `key_press`: `{"action": "key_press", "key": "Space", "duration": 0.1}`
- `mouse_click`: `{"action": "mouse_click", "x": 320, "y": 180, "button": "left", "duration": 0.05}`
- `change_scene`: `{"action": "change_scene", "scene": "res://main.tscn"}`

Validate and run a script:

```bash
godot-qa validate-script ./examples/demo_project/playback.json
godot-qa check --project ./examples/demo_project --input-script ./examples/demo_project/playback.json --duration 3
godot-qa record --project ./examples/demo_project --input-script ./examples/demo_project/playback.json --duration 3 --output ./artifacts/demo.mp4
```

*Cross-platform note: Input events are injected inside Godot via a temporary `SceneTree` GDScript (`Input.parse_input_event`), so `godot-qa check --input-script` works in headless Linux CI as well as Windows/macOS.*

## Multi-Scene Test Suites

`godot-qa suite` reads a JSON config (default `godot-qa.json`) and runs multiple smoke checks sequentially. The example at [examples/demo_project/godot-qa.json](examples/demo_project/godot-qa.json) uses:

```json
{
  "version": 1,
  "project_path": ".",
  "defaults": {
    "duration": 1.5,
    "fps": 30,
    "headless": true,
    "preheat": true,
    "fail_on_warning": false
  },
  "tests": [
    {"name": "main-playback", "scene": "res://main.tscn", "input_script": "playback.json"},
    {"name": "secondary-scene", "scene": "res://secondary.tscn", "duration": 1.0}
  ]
}
```

- `version` must be `1`. `project_path` and all file paths are resolved relative to the config file's directory.
- `defaults` sets `duration`, `fps`, `headless`, `preheat`, `fail_on_warning`, and optionally `visual_threshold` / `visual_channel_tolerance`, `capture_at` / `capture_dir`.
- Each `tests` entry requires a unique `name` and may override `scene`, `duration`, `fps`, `headless`, `fail_on_warning`, `input_script`, `capture_at` (array of non-negative timestamps in seconds, requires `"headless": false`), or `capture_dir`. Optional `baseline_image` and `current_image` must be supplied together; `diff_out` and the visual threshold/tolerance settings control the diff PNG and gate.
- Project pre-heating runs once before the first test when enabled. If any test fails, the command exits non-zero after all tests have run.
- `--json-out` writes totals plus per-test smoke and visual results; `--markdown-out` writes a PR-ready table beginning with the `<!-- godot-qa-suite-report -->` marker.

In GitHub Actions, pass the same config through the `suite-config` input; the Action runs the suite instead of the single-scene check, uploads the aggregated JSON/Markdown reports, and posts a dedicated sticky PR comment.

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
  "preheated": true,
  "timed_out": false,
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

## Supported & Tested Godot Versions

- **Supported**: Godot `4.3+` (`config_version=5` projects, Python 3.10+, zero runtime third-party dependencies).
- **CI-Verified**:
  - `4.3-stable` (default in `action.yml`): verified on `ubuntu-latest` and `windows-latest` (headless check, JSON playback, visual diff, multi-scene suite, and Linux `xvfb-run` keyframe capture).
  - `4.8-stable`: verified on `ubuntu-latest` (auto-download, official `SHA512-SUMS.txt` verification, JSON playback check, and multi-scene suite).

## Enabling PyPI Trusted Publishing (Maintainers)

`.github/workflows/release.yml` includes a `publish-pypi` job using OIDC Trusted Publishing (no PyPI API token required):

1. On [PyPI](https://pypi.org/manage/account/publishing/), add a pending publisher for owner `CNzxdehh`, repository `godot-qa`, workflow `release.yml`, environment `pypi`.
2. In GitHub repository settings, create an environment named `pypi` and add a repository variable `ENABLE_PYPI_PUBLISH` set to `true`.
3. Push any `v*` tag to build, create the GitHub Release, and publish automatically to PyPI.

## Roadmap

- **v0.1.0**: Cross-platform Python CLI (`doctor`, `check`, `record`, `export`), Godot 4 log parser, Movie Maker + FFmpeg pipeline, initial composite GitHub Action.
- **v0.2.0**: Auto Godot 4.3+ setup & caching in `action.yml`, sticky PR Markdown report comments, real Godot 4.3 CI integration tests, Ruff lint gate, PyPI Trusted Publishing workflow, PEP 639 packaging metadata.
- **v0.3.0**: Declarative JSON input playback scripts (`--input-script`, `validate-script`, cross-platform `SceneTree` driver, and Action support).
- **v0.3.1**: Windows + Ubuntu real Godot 4.3 integration CI matrix, SHA512 checksum verification for auto-downloaded Godot archives, and optional `--github-annotations` workflow commands.
- **v0.4.0**: Pure-stdlib `visual-diff` CLI for comparing 8-bit RGB/RGBA PNG screenshots, with metrics and highlighted diff PNG output.
- **v0.5.0**: GitHub Action visual regression integration (`baseline-image`/`current-image` inputs, `actions/upload-artifact@v4`, and PR comment summaries with artifact links).
- **v0.6.0**: Multi-scene test suites and configuration file (`godot-qa.json`) via `godot-qa suite` for batch smoke checks, playback, and optional visual diffs.
- **v0.7.0**: GitHub Action `suite-config` integration with suite artifact uploads and dedicated sticky PR comments.
- **v0.8.0**: Automated timed PNG keyframe capture in `check` (`--capture-at` / `--capture-dir`) and `suite` (`capture_at` / `capture_dir`), with fail-fast headless validation and `xvfb-run` Ubuntu CI verification.
- **v0.9.0**: GitHub Action integration for automated keyframe capture (`capture-at`/`capture-dir`, auto `xvfb-run` on Linux for `check` and `suite`, artifact uploads) and end-to-end capture-to-visual-diff workflows.
- **v1.0.0**: Stable release (`Development Status :: 5 - Production/Stable`) and real Godot `4.3-stable` + `4.8-stable` CI compatibility verification.
- **Post-1.0 (Maintainer-Configured)**: PyPI publication (via OIDC Trusted Publishing once `ENABLE_PYPI_PUBLISH` and PyPI publisher settings are configured) and GitHub Marketplace listing.

## Contributing

Contributions, bug reports, and Godot version compatibility fixes are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) to get started.

## License

MIT License — see [LICENSE](LICENSE).
