"""Render helpers: contact sheet, 9:16 safe-zone overlay and muxing."""

from __future__ import annotations

import json
import math
import subprocess
import tempfile
from pathlib import Path


def make_contact_sheet(
    images: list[Path],
    output_path: Path,
    cols: int = 3,
    tile_w: int = 640,
    tile_h: int = 360,
) -> Path:
    """Arrange image stills into a uniform tiled contact sheet."""
    if not images:
        raise ValueError("En az bir gorsel yolu gerekli")
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    rows = math.ceil(len(images) / max(1, cols))

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        for idx, img in enumerate(images):
            norm = tmp / f"{idx:03d}.png"
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-i",
                    str(img),
                    "-vf",
                    f"scale={tile_w}:{tile_h}:force_original_aspect_ratio=decrease,"
                    f"pad={tile_w}:{tile_h}:(ow-iw)/2:(oh-ih)/2:color=black",
                    str(norm),
                ],
                check=True,
            )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-framerate",
                "1",
                "-i",
                str(tmp / "%03d.png"),
                "-vf",
                f"tile={cols}x{rows}:padding=6",
                "-frames:v",
                "1",
                str(output_path),
            ],
            check=True,
        )
    return output_path


def generate_safe_zone_preview(
    input_path: Path,
    output_path: Path,
    frame_time: float = 0.0,
) -> Path:
    """Overlay docs/PLATFORMS.md shared 9:16 safe-zone guides (250 top, 480 bottom, 150 right, 60 left)."""
    input_path = Path(input_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    probe = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height",
                "-of",
                "json",
                str(input_path),
            ],
            text=True,
        )
    )
    st = probe["streams"][0]
    w = int(st["width"])
    h = int(st["height"])

    top = round(250 * h / 1920)
    bottom = round(480 * h / 1920)
    left = round(60 * w / 1080)
    right = round(150 * w / 1080)
    safe_w = max(1, w - left - right)
    safe_h = max(1, h - top - bottom)

    vf = ",".join(
        [
            f"drawbox=x=0:y=0:w={w}:h={top}:color=red@0.28:t=fill",
            f"drawbox=x=0:y={h - bottom}:w={w}:h={bottom}:color=red@0.28:t=fill",
            f"drawbox=x=0:y={top}:w={left}:h={safe_h}:color=red@0.28:t=fill",
            f"drawbox=x={w - right}:y={top}:w={right}:h={safe_h}:color=red@0.28:t=fill",
            f"drawbox=x={left}:y={top}:w={safe_w}:h={safe_h}:color=lime@0.90:t=4",
        ]
    )
    cmd = ["ffmpeg", "-y", "-v", "error"]
    if frame_time > 0:
        cmd.extend(["-ss", f"{frame_time:.3f}"])
    cmd.extend(["-i", str(input_path), "-frames:v", "1", "-vf", vf, str(output_path)])
    subprocess.run(cmd, check=True)
    return output_path


def mux_video_audio(video_path: Path, audio_path: Path, output_path: Path) -> Path:
    """Mux silent video stream with mixed WAV/AAC audio using faststart MP4."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(video_path),
            "-i",
            str(audio_path),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(output_path),
        ],
        check=True,
    )
    return output_path
