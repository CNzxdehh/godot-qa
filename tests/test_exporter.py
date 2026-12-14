from pathlib import Path

from godot_qa.exporter import parse_export_presets


def test_parse_export_presets(tmp_path: Path) -> None:
    cfg = """
[preset.0]

name="Windows Desktop"
platform="Windows Desktop"
runnable=true
export_path="build/game.exe"

[preset.0.options]
binary_format/embed_pck=true

[preset.1]

name="Linux"
platform="Linux"
export_path="build/game.x86_64"
"""
    (tmp_path / "export_presets.cfg").write_text(cfg, encoding="utf-8")
    presets = parse_export_presets(tmp_path)

    assert len(presets) == 2
    assert presets[0].name == "Windows Desktop"
    assert presets[0].export_path == "build/game.exe"
    assert presets[1].name == "Linux"
    assert presets[1].export_path == "build/game.x86_64"
