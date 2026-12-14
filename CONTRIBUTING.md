# Contributing to godot-qa

Thanks for considering contributing to `godot-qa`!

## Local Development

```bash
git clone https://github.com/CNzxdehh/godot-qa.git
cd godot-qa
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

## Guidelines

1. Keep runtime dependencies zero (Python 3.10+ standard library only) so `godot-qa` stays fast and portable in CI.
2. Add unit tests under `tests/` for new parsers, CLI flags, or export/record behaviors.
3. Run `pytest` before opening a pull request.
