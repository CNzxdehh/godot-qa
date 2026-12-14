"""Deterministic Movie Maker recording and FFmpeg MP4/GIF transcoding."""

from __future__ import annotations

import subprocess
from pathlib import Path

from godot_qa.engine import find_ffmpeg_binary, validate_project_dir
from godot_qa.models import RecordResult
from godot_qa.playback import temporary_gdscript_driver


def record_movie(
    godot_bin: str,
    project_dir: str | Path,
    output_path: str | Path,
    *,
    scene: str | None = None,
    duration: float = 5.0,
    fps: int = 30,
    resolution: str = "1280x720",
    make_gif: bool = False,
    extract_keyframe: bool = True,
    input_script: str | Path | None = None,
    ffmpeg_bin: str | None = None,
) -> RecordResult:
    """Capture deterministic frames via Godot 4 `--write-movie` and transcode with FFmpeg."""
    resolved_dir = validate_project_dir(project_dir)
    target = Path(output_path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)

    raw_avi = target.with_suffix(".avi")
    frames = max(1, round(duration * fps))

    base_cmd = [
        godot_bin,
        "--path",
        str(resolved_dir),
        "--write-movie",
        str(raw_avi),
        "--fixed-fps",
        str(fps),
        "--quit-after",
        str(frames),
        "--resolution",
        resolution,
    ]
    if input_script is not None:
        with temporary_gdscript_driver(input_script, initial_scene=scene) as (driver_path, _):
            cmd = [*base_cmd, "--script", str(driver_path)]
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
    else:
        cmd = list(base_cmd)
        if scene:
            cmd.append(scene)
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    if proc.returncode != 0 or not raw_avi.is_file():
        err = (proc.stderr or proc.stdout or "Godot Movie Maker failed").strip()
        return RecordResult(
            success=False,
            raw_movie_path=str(raw_avi),
            fps=fps,
            frames=frames,
            error_message=err[-500:],
        )

    ffmpeg = find_ffmpeg_binary(ffmpeg_bin)
    mp4_path: str | None = None
    gif_path: str | None = None
    keyframe_path: str | None = None

    if ffmpeg:
        mp4_target = target.with_suffix(".mp4")
        mp4_proc = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-i",
                str(raw_avi),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(mp4_target),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if mp4_proc.returncode == 0 and mp4_target.is_file():
            mp4_path = str(mp4_target)

        if make_gif:
            gif_target = target.with_suffix(".gif")
            gif_filter = (
                f"fps={min(fps, 15)},scale=720:-1:flags=lanczos,"
                "split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse"
            )
            gif_proc = subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-i",
                    str(raw_avi),
                    "-vf",
                    gif_filter,
                    str(gif_target),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            if gif_proc.returncode == 0 and gif_target.is_file():
                gif_path = str(gif_target)

        if extract_keyframe:
            png_target = target.with_suffix(".png")
            mid_sec = max(0.0, duration / 2.0)
            png_proc = subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-ss",
                    f"{mid_sec:.2f}",
                    "-i",
                    str(raw_avi),
                    "-frames:v",
                    "1",
                    str(png_target),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            if png_proc.returncode == 0 and png_target.is_file():
                keyframe_path = str(png_target)

    return RecordResult(
        success=True,
        raw_movie_path=str(raw_avi),
        mp4_path=mp4_path,
        gif_path=gif_path,
        keyframe_path=keyframe_path,
        fps=fps,
        frames=frames,
    )
