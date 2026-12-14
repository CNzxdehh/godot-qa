"""Declarative JSON input playback schema validation and GDScript driver generation."""

from __future__ import annotations

import json
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

SUPPORTED_SCHEMA_VERSION = 1
VALID_ACTIONS = frozenset(
    {"wait", "key_down", "key_up", "key_press", "mouse_click", "change_scene"}
)
VALID_MOUSE_BUTTONS = frozenset({"left", "right", "middle"})


class PlaybackScriptError(ValueError):
    """Raised when a declarative input playback JSON script is invalid."""


@dataclass(slots=True)
class PlaybackStep:
    action: str
    seconds: float | None = None
    key: str | None = None
    duration: float | None = None
    x: float | None = None
    y: float | None = None
    button: str | None = None
    scene: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass(slots=True)
class PlaybackScript:
    version: int
    steps: list[PlaybackStep]

    def estimated_duration(self) -> float:
        total = 0.0
        for step in self.steps:
            if step.action == "wait" and step.seconds is not None:
                total += step.seconds
            elif step.action in ("key_press", "mouse_click") and step.duration is not None:
                total += step.duration
        return round(total, 3)

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "step_count": len(self.steps),
            "estimated_duration_seconds": self.estimated_duration(),
            "steps": [s.to_dict() for s in self.steps],
        }


def _require_non_negative_number(value: Any, field: str, index: int) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise PlaybackScriptError(f"Step {index}: '{field}' must be a non-negative number.")
    return float(value)


def _require_non_empty_str(value: Any, field: str, index: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PlaybackScriptError(f"Step {index}: '{field}' must be a non-empty string.")
    return value.strip()


def load_playback_script(script_path: str | Path) -> PlaybackScript:
    """Load and validate a declarative JSON input playback script."""
    path = Path(script_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Input playback script not found: {path}")

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise PlaybackScriptError(f"Invalid JSON in {path.name}: {exc}") from exc

    if not isinstance(raw, dict):
        raise PlaybackScriptError("Playback script root must be a JSON object.")

    version = raw.get("version", SUPPORTED_SCHEMA_VERSION)
    if isinstance(version, bool) or version != SUPPORTED_SCHEMA_VERSION:
        raise PlaybackScriptError(
            f"Unsupported playback schema version: {version!r} "
            f"(expected {SUPPORTED_SCHEMA_VERSION})."
        )

    raw_steps = raw.get("steps")
    if not isinstance(raw_steps, list) or not raw_steps:
        raise PlaybackScriptError("'steps' must be a non-empty JSON array.")

    steps: list[PlaybackStep] = []
    for idx, item in enumerate(raw_steps):
        if not isinstance(item, dict):
            raise PlaybackScriptError(f"Step {idx}: must be a JSON object.")
        action = item.get("action")
        if action not in VALID_ACTIONS:
            allowed = ", ".join(sorted(VALID_ACTIONS))
            raise PlaybackScriptError(
                f"Step {idx}: unsupported action {action!r} (allowed: {allowed})."
            )

        if action == "wait":
            seconds = _require_non_negative_number(item.get("seconds"), "seconds", idx)
            steps.append(PlaybackStep(action=action, seconds=seconds))
        elif action in ("key_down", "key_up"):
            key = _require_non_empty_str(item.get("key"), "key", idx)
            steps.append(PlaybackStep(action=action, key=key))
        elif action == "key_press":
            key = _require_non_empty_str(item.get("key"), "key", idx)
            dur_val = item.get("duration", 0.05)
            duration = _require_non_negative_number(dur_val, "duration", idx)
            steps.append(PlaybackStep(action=action, key=key, duration=duration))
        elif action == "mouse_click":
            x = _require_non_negative_number(item.get("x"), "x", idx)
            y = _require_non_negative_number(item.get("y"), "y", idx)
            button = item.get("button", "left")
            if button not in VALID_MOUSE_BUTTONS:
                raise PlaybackScriptError(
                    f"Step {idx}: 'button' must be one of {sorted(VALID_MOUSE_BUTTONS)}."
                )
            dur_val = item.get("duration", 0.05)
            duration = _require_non_negative_number(dur_val, "duration", idx)
            steps.append(
                PlaybackStep(action=action, x=x, y=y, button=button, duration=duration)
            )
        elif action == "change_scene":
            scene = _require_non_empty_str(item.get("scene"), "scene", idx)
            if not scene.startswith("res://"):
                raise PlaybackScriptError(
                    f"Step {idx}: 'scene' must be a Godot resource path starting with 'res://'."
                )
            steps.append(PlaybackStep(action=action, scene=scene))

    return PlaybackScript(version=version, steps=steps)


def _expand_events(script: PlaybackScript) -> list[dict[str, Any]]:
    """Expand high-level steps into atomic timed commands for the GDScript SceneTree runner."""
    expanded: list[dict[str, Any]] = []
    for step in script.steps:
        if step.action == "wait":
            expanded.append({"op": "wait", "seconds": step.seconds or 0.0})
        elif step.action == "key_down":
            expanded.append({"op": "key", "key": step.key, "pressed": True})
        elif step.action == "key_up":
            expanded.append({"op": "key", "key": step.key, "pressed": False})
        elif step.action == "key_press":
            expanded.append({"op": "key", "key": step.key, "pressed": True})
            expanded.append({"op": "wait", "seconds": step.duration or 0.05})
            expanded.append({"op": "key", "key": step.key, "pressed": False})
        elif step.action == "mouse_click":
            expanded.append(
                {
                    "op": "mouse",
                    "x": step.x,
                    "y": step.y,
                    "button": step.button or "left",
                    "pressed": True,
                }
            )
            expanded.append({"op": "wait", "seconds": step.duration or 0.05})
            expanded.append(
                {
                    "op": "mouse",
                    "x": step.x,
                    "y": step.y,
                    "button": step.button or "left",
                    "pressed": False,
                }
            )
        elif step.action == "change_scene":
            expanded.append({"op": "change_scene", "scene": step.scene})
    return expanded


def generate_gdscript_driver(
    script: PlaybackScript,
    *,
    initial_scene: str | None = None,
) -> str:
    """Generate a self-contained Godot 4 SceneTree GDScript that replays input events."""
    events_json = json.dumps(_expand_events(script), ensure_ascii=True)
    scene_literal = json.dumps(initial_scene or "", ensure_ascii=True)

    return f"""extends SceneTree

const INITIAL_SCENE := {scene_literal}
const EVENTS_JSON := {json.dumps(events_json, ensure_ascii=True)}

var _events: Array = []
var _index: int = 0
var _wait_remaining: float = 0.0
var _initialized: bool = false


func _initialize() -> void:
	var parsed = JSON.parse_string(EVENTS_JSON)
	if typeof(parsed) == TYPE_ARRAY:
		_events = parsed
	else:
		push_error("godot-qa playback: failed to parse embedded events JSON")
		return

	var target_scene := INITIAL_SCENE
	if target_scene == "":
		target_scene = str(ProjectSettings.get_setting("application/run/main_scene", ""))
	if target_scene != "":
		var err := change_scene_to_file(target_scene)
		if err != OK:
			push_error("godot-qa playback: failed to load initial scene: " + target_scene)
	_initialized = true
	print("[godot-qa-playback] loaded ", _events.size(), " atomic event(s)")


func _process(delta: float) -> bool:
	if not _initialized:
		return false

	if _wait_remaining > 0.0:
		_wait_remaining -= delta
		if _wait_remaining > 0.0:
			return false

	while _index < _events.size():
		var item: Dictionary = _events[_index]
		_index += 1
		var op := str(item.get("op", ""))
		if op == "wait":
			var secs := float(item.get("seconds", 0.0))
			if secs > 0.0:
				_wait_remaining = secs
				break
		elif op == "key":
			_dispatch_key(str(item.get("key", "")), bool(item.get("pressed", false)))
		elif op == "mouse":
			_dispatch_mouse(
				float(item.get("x", 0.0)),
				float(item.get("y", 0.0)),
				str(item.get("button", "left")),
				bool(item.get("pressed", false))
			)
		elif op == "change_scene":
			var next_scene := str(item.get("scene", ""))
			var err := change_scene_to_file(next_scene)
			if err != OK:
				push_error("godot-qa playback: failed to change scene to " + next_scene)

	return false


func _dispatch_key(key_name: String, pressed: bool) -> void:
	var code := OS.find_keycode_from_string(key_name)
	if code == KEY_NONE:
		push_error("godot-qa playback: unknown key name: " + key_name)
		return
	var ev := InputEventKey.new()
	ev.keycode = code
	ev.physical_keycode = code
	ev.pressed = pressed
	Input.parse_input_event(ev)


func _dispatch_mouse(x: float, y: float, button: String, pressed: bool) -> void:
	var ev := InputEventMouseButton.new()
	ev.position = Vector2(x, y)
	ev.global_position = Vector2(x, y)
	ev.pressed = pressed
	if button == "right":
		ev.button_index = MOUSE_BUTTON_RIGHT
	elif button == "middle":
		ev.button_index = MOUSE_BUTTON_MIDDLE
	else:
		ev.button_index = MOUSE_BUTTON_LEFT
	Input.parse_input_event(ev)
"""


@contextmanager
def temporary_gdscript_driver(
    script_path: str | Path,
    *,
    initial_scene: str | None = None,
) -> Iterator[tuple[Path, PlaybackScript]]:
    """Validate a playback script and materialize a temporary Godot 4 SceneTree driver."""
    parsed = load_playback_script(script_path)
    code = generate_gdscript_driver(parsed, initial_scene=initial_scene)
    with tempfile.TemporaryDirectory(prefix="godot_qa_playback_") as tmp_dir:
        driver_path = Path(tmp_dir) / "playback_driver.gd"
        driver_path.write_text(code, encoding="utf-8", newline="\n")
        yield driver_path, parsed
