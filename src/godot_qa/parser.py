"""Parsers for Godot 4 stdout/stderr diagnostic logs."""

from __future__ import annotations

import re

from godot_qa.models import DiagnosticEntry

_AT_LOCATION_RE = re.compile(
    r"\s+at:\s*(?:[^\(]+\()?(?P<source>(?:res://|user://)?[^:\s\)]+):(?P<line>\d+)"
)
_INLINE_RES_RE = re.compile(r"""(?P<source>res://[^:\s\)"']+):(?P<line>\d+)""")


def parse_godot_logs(log_text: str) -> list[DiagnosticEntry]:
    """Extract structured errors and warnings from Godot 4 console logs."""
    diagnostics: list[DiagnosticEntry] = []
    lines = log_text.splitlines()

    idx = 0
    while idx < len(lines):
        raw_line = lines[idx]
        stripped = raw_line.strip()
        entry: DiagnosticEntry | None = None

        if stripped.startswith("SCRIPT ERROR:"):
            msg = stripped.removeprefix("SCRIPT ERROR:").strip()
            entry = DiagnosticEntry(level="error", category="script_error", message=msg)
        elif stripped.startswith("USER ERROR:"):
            msg = stripped.removeprefix("USER ERROR:").strip()
            entry = DiagnosticEntry(level="error", category="engine_error", message=msg)
        elif stripped.startswith("ERROR:"):
            msg = stripped.removeprefix("ERROR:").strip()
            category = (
                "resource_error"
                if "ext_resource" in msg or "Failed loading resource" in msg
                else "engine_error"
            )
            if "shader" in msg.lower():
                category = "shader_error"
            entry = DiagnosticEntry(level="error", category=category, message=msg)
        elif stripped.startswith(("USER WARNING:", "WARNING:")):
            prefix = "USER WARNING:" if stripped.startswith("USER WARNING:") else "WARNING:"
            msg = stripped.removeprefix(prefix).strip()
            entry = DiagnosticEntry(level="warning", category="warning", message=msg)

        if entry is not None:
            inline_match = _INLINE_RES_RE.search(entry.message)
            if inline_match:
                entry.source = inline_match.group("source")
                entry.line = int(inline_match.group("line"))

            # Inspect the immediately following "at: ..." line for source/line metadata
            if idx + 1 < len(lines):
                next_line = lines[idx + 1]
                loc_match = _AT_LOCATION_RE.search(next_line)
                if loc_match:
                    entry.source = loc_match.group("source")
                    entry.line = int(loc_match.group("line"))
                    idx += 1

            diagnostics.append(entry)

        idx += 1

    return diagnostics
