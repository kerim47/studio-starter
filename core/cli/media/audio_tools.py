"""Audio processing, breath trimming, loudness measurement/normalization and SRT generation."""

from __future__ import annotations

import json
import math
import re
import struct
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any


def _run_quiet(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _pcm_rms(buf: bytes) -> float:
    if not buf:
        return 0.0
    samples = struct.unpack(f"<{len(buf) // 2}h", buf)
    return math.sqrt(sum(x * x for x in samples) / max(1, len(samples)))


def _crossfade_pcm(left: bytes, right: bytes) -> bytes:
    a = struct.unpack(f"<{len(left) // 2}h", left)
    b = struct.unpack(f"<{len(right) // 2}h", right)
    n = len(a)
    if n == 0:
        return b""
    denom = max(1, n - 1)
    blended = [
        round(x * (1.0 - i / denom) + y * (i / denom))
        for i, (x, y) in enumerate(zip(a, b))
    ]
    return struct.pack(f"<{n}h", *blended)


def _extract_words_from_alignment(
    alignment_doc: dict[str, Any], shift: float, index: int, chunk: int
) -> list[dict[str, Any]]:
    q = alignment_doc.get("alignment", alignment_doc)
    chars = list(q["characters"])
    starts = q["character_start_times_seconds"]
    ends = q["character_end_times_seconds"]
    out: list[dict[str, Any]] = []
    start: int | None = None
    for idx, ch in enumerate(chars + [" "]):
        if not ch.isspace() and start is None:
            start = idx
        elif ch.isspace() and start is not None:
            out.append(
                {
                    "i": index + len(out),
                    "word": "".join(chars[start:idx]),
                    "start": float(starts[start]) + shift,
                    "end": float(ends[idx - 1]) + shift,
                    "chunk": chunk,
                }
            )
            start = None
    return out


def trim_breaths(
    parts: list[tuple[Path, Path]],
    output_wav: Path,
    words_out: Path | None = None,
    cuts_out: Path | None = None,
    threshold_db: float = -45.0,
    sentence_ms: int = 250,
    inner_ms: int = 120,
) -> dict[str, Any]:
    """Trim silences/breaths across (audio, alignment_json) parts with 10ms crossfades."""
    if not parts:
        raise ValueError("En az bir (ses, hizalama) parcasi gerekli")

    output_wav = Path(output_wav)
    output_wav.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as td:
        tmp_dir = Path(td)
        raw_wavs: list[Path] = []
        all_words: list[dict[str, Any]] = []
        offset = 0.0
        index = 0

        for chunk, (audio_path, align_path) in enumerate(parts):
            raw_wav = tmp_dir / f"chunk_{chunk}.wav"
            _run_quiet(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-i",
                    str(audio_path),
                    "-ac",
                    "1",
                    "-ar",
                    "48000",
                    "-c:a",
                    "pcm_s16le",
                    str(raw_wav),
                ]
            )
            raw_wavs.append(raw_wav)
            with wave.open(str(raw_wav), "rb") as wf:
                duration = wf.getnframes() / wf.getframerate()
            align_doc = json.loads(Path(align_path).read_text(encoding="utf-8"))
            chunk_words = _extract_words_from_alignment(align_doc, offset, index, chunk)
            all_words.extend(chunk_words)
            index += len(chunk_words)
            offset += duration

        joined = tmp_dir / "joined.wav"
        concat_args = ["ffmpeg", "-y", "-v", "error"]
        for rw in raw_wavs:
            concat_args.extend(["-i", str(rw)])
        concat_args.extend(
            [
                "-filter_complex",
                f"concat=n={len(raw_wavs)}:v=0:a=1",
                "-c:a",
                "pcm_s16le",
                str(joined),
            ]
        )
        _run_quiet(concat_args)

        with wave.open(str(joined), "rb") as wf:
            rate = wf.getframerate()
            pcm_data = wf.readframes(wf.getnframes())

    before_sec = len(pcm_data) / (2 * rate)
    block = max(1, rate // 100)
    threshold = 32767.0 * (10.0 ** (threshold_db / 20.0))
    quiet = [
        _pcm_rms(pcm_data[2 * i : 2 * min(i + block, len(pcm_data) // 2)]) < threshold
        for i in range(0, len(pcm_data) // 2, block)
    ]

    fade = 0.010
    cuts: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    for a, b in zip(all_words, all_words[1:]):
        left = a["end"] + 0.030
        right = b["start"] - 0.030
        gap = right - left
        target = (sentence_ms if a["word"].endswith((".", "!", "?", ";", ":")) else inner_ms) / 1000.0
        if gap <= target:
            continue
        raw_remove = gap - target + fade
        lo = math.ceil(left * 100.0)
        hi = math.floor(right * 100.0)
        runs: list[tuple[int, int]] = []
        run_start: int | None = None
        for j in range(max(0, lo), min(len(quiet), hi) + 1):
            if j < hi and quiet[j] and run_start is None:
                run_start = j
            elif (j == hi or not quiet[j]) and run_start is not None:
                runs.append((run_start, j))
                run_start = None
        valid = [r for r in runs if (r[1] - r[0]) * 0.01 >= raw_remove]
        if not valid:
            skipped.append(
                {
                    "after": a["i"],
                    "before": b["i"],
                    "reason": "korunan aralikta yeterli sessizlik yok",
                }
            )
            continue
        best = max(valid, key=lambda r: r[1] - r[0])
        s = max(best[0] / 100.0, (left + right - raw_remove) / 2.0)
        s = min(s, best[1] / 100.0 - raw_remove)
        e = s + raw_remove
        if s < left or e > right:
            skipped.append({"after": a["i"], "before": b["i"], "reason": "kelime koruma payi"})
            continue
        cuts.append(
            {
                "start": round(s, 6),
                "end": round(e, 6),
                "removed": round(raw_remove - fade, 6),
                "crossfade_ms": 10,
                "after_word": a["i"],
                "before_word": b["i"],
            }
        )

    out_chunks: list[bytes] = []
    cursor = 0
    fade_samples = max(1, round(rate * fade))
    total_samples = len(pcm_data) // 2
    for c in cuts:
        s_idx = min(total_samples, round(c["start"] * rate))
        e_idx = min(total_samples, round(c["end"] * rate))
        if s_idx > cursor:
            out_chunks.append(pcm_data[2 * cursor : 2 * s_idx])
        left_fade = pcm_data[2 * s_idx : 2 * min(total_samples, s_idx + fade_samples)]
        right_fade = pcm_data[2 * max(0, e_idx - fade_samples) : 2 * e_idx]
        if len(left_fade) == len(right_fade) and len(left_fade) > 0:
            out_chunks.append(_crossfade_pcm(left_fade, right_fade))
        cursor = e_idx
    if cursor < total_samples:
        out_chunks.append(pcm_data[2 * cursor :])
    final_pcm = b"".join(out_chunks)

    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(final_pcm)

    after_sec = len(final_pcm) / (2 * rate)

    def shift_time(t: float) -> float:
        removed = sum(c["removed"] for c in cuts if c["end"] <= t)
        return round(max(0.0, t - removed), 4)

    shifted_words = [
        {
            **w,
            "start": shift_time(w["start"]),
            "end": shift_time(w["end"]),
        }
        for w in all_words
    ]

    if words_out is not None:
        words_out = Path(words_out)
        words_out.parent.mkdir(parents=True, exist_ok=True)
        words_out.write_text(
            json.dumps({"duration": round(after_sec, 4), "words": shifted_words}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    if cuts_out is not None:
        cuts_out = Path(cuts_out)
        cuts_out.parent.mkdir(parents=True, exist_ok=True)
        cuts_out.write_text(
            json.dumps({"cuts": cuts, "skipped": skipped}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    return {
        "before_sec": round(before_sec, 4),
        "after_sec": round(after_sec, 4),
        "removed_sec": round(before_sec - after_sec, 4),
        "cuts_count": len(cuts),
        "skipped_count": len(skipped),
        "words": shifted_words,
    }


def measure_loudness(
    media_path: Path, target_lufs: float = -14.0, true_peak: float = -1.5, lra: float = 11.0
) -> dict[str, Any]:
    """Measure integrated LUFS, true peak and LRA using ffmpeg loudnorm."""
    proc = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(media_path),
            "-vn",
            "-af",
            f"loudnorm=I={target_lufs}:TP={true_peak}:LRA={lra}:print_format=json",
            "-f",
            "null",
            "-",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    matches = re.findall(r'\{\s*"input_i".*?\}', proc.stderr, re.S)
    if not matches:
        raise RuntimeError(f"loudnorm ciktisi okunamadi: {media_path}\n{proc.stderr[-400:]}")
    raw = json.loads(matches[-1])
    in_i = float(raw["input_i"])
    in_tp = float(raw["input_tp"])
    in_lra = float(raw["input_lra"])
    in_thresh = float(raw["input_thresh"])
    offset = float(raw["target_offset"])
    passes = (target_lufs - 1.0 <= in_i <= target_lufs + 1.0) and (in_tp <= true_peak + 0.05) and (in_lra <= lra + 0.5)
    return {
        "integrated_lufs": in_i,
        "true_peak_dbtp": in_tp,
        "lra": in_lra,
        "threshold": in_thresh,
        "offset": offset,
        "passes_r001": passes,
    }


def normalize_loudness(
    input_path: Path,
    output_path: Path,
    target_lufs: float = -14.0,
    true_peak: float = -1.5,
    lra: float = 11.0,
) -> dict[str, Any]:
    """Two-pass EBU R128 loudness normalization to -14 LUFS / -1.5 dBTP."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    m = measure_loudness(Path(input_path), target_lufs=target_lufs, true_peak=true_peak, lra=lra)
    filt = (
        f"loudnorm=I={target_lufs}:TP={true_peak}:LRA={lra}:"
        f"measured_I={m['integrated_lufs']}:measured_TP={m['true_peak_dbtp']}:"
        f"measured_LRA={m['lra']}:measured_thresh={m['threshold']}:"
        f"offset={m['offset']}:linear=true:print_format=summary"
    )
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(input_path), "-vn", "-af", filt, "-ar", "48000"]
    if output_path.suffix.lower() == ".wav":
        cmd.extend(["-c:a", "pcm_s16le"])
    else:
        cmd.extend(["-c:a", "aac", "-b:a", "192k"])
    cmd.append(str(output_path))
    _run_quiet(cmd)
    return measure_loudness(output_path, target_lufs=target_lufs, true_peak=true_peak, lra=lra)


def _format_srt_ts(sec: float) -> str:
    ms_total = max(0, round(sec * 1000))
    hours = ms_total // 3_600_000
    minutes = (ms_total // 60_000) % 60
    seconds = (ms_total // 1000) % 60
    millis = ms_total % 1000
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def words_to_srt(words_data: dict[str, Any] | list[dict[str, Any]], max_words: int = 8, max_chars: int = 48) -> str:
    """Convert word timestamps JSON into clean ordered SRT subtitle blocks."""
    raw_words = words_data.get("words", []) if isinstance(words_data, dict) else words_data
    normalized: list[dict[str, Any]] = []
    for item in raw_words:
        text = str(item.get("word") if "word" in item else item.get("w", "")).strip()
        if not text:
            continue
        normalized.append(
            {
                "text": text,
                "start": float(item["start"]),
                "end": float(item["end"]),
                "section": item.get("section"),
            }
        )

    cues: list[list[dict[str, Any]]] = []
    cur: list[dict[str, Any]] = []
    for w in normalized:
        cur_chars = sum(len(x["text"]) + 1 for x in cur)
        if cur and (
            cur[0].get("section") != w.get("section")
            or len(cur) >= max_words
            or cur_chars + len(w["text"]) > max_chars
        ):
            cues.append(cur)
            cur = []
        cur.append(w)
        if re.search(r"[.?!:]$", w["text"]):
            cues.append(cur)
            cur = []
    if cur:
        cues.append(cur)

    blocks: list[str] = []
    for idx, cue in enumerate(cues, 1):
        start_s = cue[0]["start"]
        end_s = max(start_s + 0.05, cue[-1]["end"])
        line = " ".join(x["text"] for x in cue)
        blocks.append(f"{idx}\n{_format_srt_ts(start_s)} --> {_format_srt_ts(end_s)}\n{line}")
    return ("\n\n".join(blocks) + "\n") if blocks else ""
