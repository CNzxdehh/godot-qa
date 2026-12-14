from godot_qa.parser import parse_godot_logs


def test_parse_script_and_engine_errors() -> None:
    sample = """
Godot Engine v4.3.stable.official
SCRIPT ERROR: Invalid call. Nonexistent function 'fire' in base 'Node3D'.
   at: _physics_process (res://scripts/turret.gd:58)
ERROR: [ext_resource] referenced non-existent resource: res://textures/missing.png
WARNING: Unused variable 'delta' in res://scripts/ui.gd:12
"""
    diags = parse_godot_logs(sample)
    assert len(diags) == 3

    assert diags[0].level == "error"
    assert diags[0].category == "script_error"
    assert diags[0].source == "res://scripts/turret.gd"
    assert diags[0].line == 58

    assert diags[1].level == "error"
    assert diags[1].category == "resource_error"

    assert diags[2].level == "warning"
    assert diags[2].source == "res://scripts/ui.gd"
    assert diags[2].line == 12


def test_parse_clean_log_returns_empty() -> None:
    assert parse_godot_logs("Godot Engine v4.3.stable\ngodot-qa demo scene initialized\n") == []
