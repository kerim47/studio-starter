"""Technical video/audio QA checks using ffmpeg/ffprobe."""

from __future__ import annotations

import json
import math
import statistics
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .audio_tools import measure_loudness


def _pcm_rms(buf: bytes) -> int:
    if not buf:
        return 0
    samples = struct.unpack(f"<{len(buf) // 2}h", buf)
    return int(math.sqrt(sum(x * x for x in samples) / max(1, len(samples))))


def check_decode(video_path: Path) -> dict[str, Any]:
    """Verify full stream decode with zero errors and inspect stream metadata."""
    probe_raw = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name,pix_fmt,width,height,r_frame_rate",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(video_path),
        ],
        text=True,
    )
    probe = json.loads(probe_raw)
    streams = probe.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if v_stream is None:
        raise RuntimeError(f"Video akisi bulunamadi: {video_path}")

    decode_proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video_path), "-f", "null", "-"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    decode_errors = [ln for ln in decode_proc.stderr.splitlines() if ln.strip()]
    return {
        "ok": decode_proc.returncode == 0 and len(decode_errors) == 0,
        "errors": decode_errors,
        "width": int(v_stream["width"]),
        "height": int(v_stream["height"]),
        "fps": str(v_stream.get("r_frame_rate", "")),
        "video_codec": str(v_stream.get("codec_name", "")),
        "pix_fmt": str(v_stream.get("pix_fmt", "")),
        "has_audio": a_stream is not None,
        "audio_codec": str(a_stream.get("codec_name", "")) if a_stream else None,
        "duration_sec": float(probe.get("format", {}).get("duration", 0.0)),
    }


def check_frame_diff(
    video_path: Path,
    factor: float = 6.0,
    cuts: set[int] | None = None,
    width: int = 160,
) -> dict[str, Any]:
    """Detect abnormal inter-frame jumps and A-B-A single-frame flickers."""
    cuts = cuts or set()
    info = json.loads(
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
                str(video_path),
            ],
            text=True,
        )
    )
    st = info["streams"][0]
    w = width
    h = round(w * int(st["height"]) / int(st["width"]))
    h += h % 2
    size = w * h

    proc = subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(video_path),
            "-vf",
            f"scale={w}:{h},format=gray",
            "-f",
            "rawvideo",
            "-",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    assert proc.stdout is not None
    prev: bytes | None = None
    diffs: list[float] = []
    frame_count = 0
    try:
        while True:
            frame = proc.stdout.read(size)
            if len(frame) != size:
                break
            if prev is not None:
                diffs.append(sum(abs(x - y) for x, y in zip(prev, frame)) / size)
            prev = frame
            frame_count += 1
    finally:
        proc.stdout.close()
        if proc.stderr is not None:
            proc.stderr.close()
        proc.wait()

    med = statistics.median(diffs) if diffs else 0.0
    thresh = med * factor
    peaks: list[int] = []
    flickers: list[int] = []
    for idx, d in enumerate(diffs, 1):
        excluded = idx in cuts or (idx - 1) in cuts
        if excluded:
            continue
        if med > 0 and d > thresh:
            peaks.append(idx)
        elif med == 0 and d > 5.0:
            peaks.append(idx)
        if idx >= 2 and abs(diffs[idx - 2] - d) < max(1.0, med * 0.5) and diffs[idx - 1] > max(thresh, d * 1.5, 5.0):
            flickers.append(idx)

    return {
        "frames": frame_count,
        "median_mad": round(med, 4),
        "threshold": round(thresh, 4),
        "peaks": peaks,
        "flickers": flickers,
        "flicker_count": len(flickers),
    }


def check_loop_seam(
    video_path: Path,
    psnr_min: float = 35.0,
    seam_sec: float = 2.0,
    seam_out: Path | None = None,
) -> dict[str, Any]:
    """Measure visual (PSNR/SSIM-luma) and audio continuity between last and first frames."""
    dur = float(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=nw=1:nk=1",
                str(video_path),
            ],
            text=True,
        ).strip()
    )
    streams = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(video_path)],
            text=True,
        )
    )["streams"]
    has_audio = any(s.get("codec_type") == "audio" for s in streams)

    if seam_out is not None:
        seam_out = Path(seam_out)
        seam_out.parent.mkdir(parents=True, exist_ok=True)
        clip_len = min(seam_sec, max(0.2, dur / 2.0))
        fc = (
            f"[0:v]trim=start={max(0.0, dur - clip_len)}:end={dur},setpts=PTS-STARTPTS[v1];"
            f"[0:v]trim=end={clip_len},setpts=PTS-STARTPTS[v2];"
            "[v1][v2]concat=n=2:v=1:a=0[v]"
        )
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(video_path)]
        if has_audio:
            fc += (
                f";[0:a]atrim=start={max(0.0, dur - clip_len)}:end={dur},asetpts=PTS-STARTPTS[a1];"
                f"[0:a]atrim=end={clip_len},asetpts=PTS-STARTPTS[a2];"
                "[a1][a2]concat=n=2:v=0:a=1[a]"
            )
            cmd.extend(["-filter_complex", fc, "-map", "[v]", "-map", "[a]", str(seam_out)])
        else:
            cmd.extend(["-filter_complex", fc, "-map", "[v]", str(seam_out)])
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-sseof",
                "-0.25",
                "-i",
                str(video_path),
                "-vf",
                "scale=160:-2,format=gray",
                str(tmp / "last_%03d.pgm"),
            ],
            check=True,
        )
        last_frames = sorted(tmp.glob("last_*.pgm"))
        if not last_frames:
            raise RuntimeError(f"Son kare cikartilamadi: {video_path}")

        first_pgm = tmp / "first.pgm"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(video_path),
                "-frames:v",
                "1",
                "-vf",
                "scale=160:-2,format=gray",
                str(first_pgm),
            ],
            check=True,
        )
        imgs = [
            last_frames[-1].read_bytes().split(b"255\n", 1)[1],
            first_pgm.read_bytes().split(b"255\n", 1)[1],
        ]

    mse = sum((x - y) ** 2 for x, y in zip(imgs[0], imgs[1])) / max(1, len(imgs[0]))
    psnr = 99.0 if mse == 0 else 10.0 * math.log10((255.0 * 255.0) / mse)
    mu1 = sum(imgs[0]) / max(1, len(imgs[0]))
    mu2 = sum(imgs[1]) / max(1, len(imgs[1]))
    ssim_luma = (2.0 * mu1 * mu2 + 6.5) / (mu1 * mu1 + mu2 * mu2 + 6.5)

    result: dict[str, Any] = {
        "psnr_db": round(psnr, 2),
        "ssim_luma": round(ssim_luma, 5),
        "passes_psnr": psnr >= psnr_min,
    }
    if has_audio:
        raw_audio = subprocess.check_output(
            ["ffmpeg", "-v", "error", "-i", str(video_path), "-ac", "1", "-ar", "48000", "-f", "s16le", "-"]
        )
        n = len(raw_audio) // 2
        w50 = min(n, 2400)
        if w50 > 0:
            def _peak(chunk: bytes) -> int:
                samples = struct.unpack(f"<{len(chunk) // 2}h", chunk)
                return max((abs(x) for x in samples), default=1)

            pre = max(1, _peak(raw_audio[2 * (n - w50) :]))
            post = max(1, _peak(raw_audio[: 2 * w50]))
            jump = 20.0 * math.log10(max(pre, post) / max(1, min(pre, post)))
            w1s = min(n, 48000)
            rms_end = 20.0 * math.log10(max(1, _pcm_rms(raw_audio[2 * (n - w1s) :])) / 32767.0)
            rms_start = 20.0 * math.log10(max(1, _pcm_rms(raw_audio[: 2 * w1s])) / 32767.0)
            result["audio_peak_jump_db"] = round(jump, 2)
            result["audio_rms_diff_db"] = round(abs(rms_end - rms_start), 2)
    return result


def check_av_sync(video_path: Path, reference_audio: Path | None = None) -> dict[str, Any]:
    """Measure container stream start offset and optional envelope cross-correlation shift."""
    info = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(video_path)],
            text=True,
        )
    )
    streams = info["streams"]
    v = next(s for s in streams if s.get("codec_type") == "video")
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if a is None:
        return {"has_audio": False, "container_start_offset_ms": 0.0, "first_audible_sample_offset_ms": 0.0}

    base_ms = (float(a.get("start_time", 0.0)) - float(v.get("start_time", 0.0))) * 1000.0
    raw = subprocess.check_output(
        ["ffmpeg", "-v", "error", "-i", str(video_path), "-ac", "1", "-ar", "48000", "-f", "s16le", "-"]
    )
    block = 480
    first_idx = next((i for i in range(0, len(raw) // 2, block) if _pcm_rms(raw[2 * i : 2 * (i + block)]) > 100), 0)
    res: dict[str, Any] = {
        "has_audio": True,
        "container_start_offset_ms": round(base_ms, 3),
        "first_audible_sample_offset_ms": round(first_idx / 48.0, 3),
    }
    if reference_audio is not None:
        ref = subprocess.check_output(
            ["ffmpeg", "-v", "error", "-i", str(reference_audio), "-ac", "1", "-ar", "48000", "-f", "s16le", "-"]
        )
        env = lambda d: [_pcm_rms(d[2 * i : 2 * (i + 480)]) for i in range(0, min(len(d) // 2, 480 * 3000), 480)]
        a_env, b_env = env(ref), env(raw)
        if a_env and b_env:
            best_lag = max(
                range(-100, 101),
                key=lambda lag: sum(
                    a_env[i] * b_env[i + lag]
                    for i in range(max(0, -lag), min(len(a_env), len(b_env) - lag))
                ),
            )
            res["reference_shift_ms"] = round(best_lag * 10.0, 1)
    return res


def run_full_qa(
    video_path: Path,
    reference_audio: Path | None = None,
    check_loop: bool = False,
    report_path: Path | None = None,
) -> dict[str, Any]:
    """Run full technical QA suite and optionally write a Markdown report."""
    video_path = Path(video_path)
    decode = check_decode(video_path)
    frame_diff = check_frame_diff(video_path)
    loudness: dict[str, Any] | None = None
    av_sync: dict[str, Any] | None = None
    loop_seam: dict[str, Any] | None = None

    if decode["has_audio"]:
        loudness = measure_loudness(video_path)
        av_sync = check_av_sync(video_path, reference_audio=reference_audio)
    if check_loop:
        loop_seam = check_loop_seam(video_path)

    ok = decode["ok"] and frame_diff["flicker_count"] == 0
    if loudness is not None:
        ok = ok and bool(loudness["passes_r001"])
    if av_sync is not None and "reference_shift_ms" in av_sync:
        ok = ok and abs(float(av_sync["reference_shift_ms"])) <= 40.0
    if loop_seam is not None:
        ok = ok and bool(loop_seam["passes_psnr"])

    report_data: dict[str, Any] = {
        "ok": ok,
        "decode": decode,
        "frame_diff": frame_diff,
        "loudness": loudness,
        "av_sync": av_sync,
        "loop_seam": loop_seam,
    }

    if report_path is not None:
        report_path = Path(report_path)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            f"# Teknik QA Raporu — {video_path.name}",
            "",
            f"- Genel Sonuc: **{'GECTI' if ok else 'KALDI'}**",
            f"- Cozunurluk / FPS: `{decode['width']}x{decode['height']}` @ `{decode['fps']}` ({decode['duration_sec']:.2f}s)",
            f"- Codec / Pixel: `{decode['video_codec']}` / `{decode['pix_fmt']}` | Decode hata: {len(decode['errors'])}",
            f"- Kare farki: toplam {frame_diff['frames']} kare, medyan MAD `{frame_diff['median_mad']}`, tepe {len(frame_diff['peaks'])}, A-B-A titreme {frame_diff['flicker_count']}",
        ]
        if loudness is not None:
            lines.append(
                f"- Ses (R-001): `{loudness['integrated_lufs']:.2f} LUFS`, TP `{loudness['true_peak_dbtp']:.2f} dBTP`, LRA `{loudness['lra']:.2f}` ({'GECTI' if loudness['passes_r001'] else 'KALDI'})"
            )
        if av_sync is not None:
            lines.append(
                f"- A/V Senkron: baslangic farki `{av_sync['container_start_offset_ms']} ms`, ilk ses `{av_sync['first_audible_sample_offset_ms']} ms`"
                + (f", referans kayma `{av_sync['reference_shift_ms']} ms`" if "reference_shift_ms" in av_sync else "")
            )
        if loop_seam is not None:
            lines.append(
                f"- Dongu Dikisi: PSNR `{loop_seam['psnr_db']} dB`, SSIM_luma `{loop_seam['ssim_luma']}` ({'GECTI' if loop_seam['passes_psnr'] else 'KALDI'})"
            )
        report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return report_data
