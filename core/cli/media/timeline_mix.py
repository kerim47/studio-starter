#!/usr/bin/env python3
"""Zaman çizelgesinden diyalog + SFX + ortam miksi (stdlib + ffmpeg).

Kullanım:
  python3 core/cli/media/timeline_mix.py <bolum>/audio/timeline.json

timeline.json:
  {"duration": 30.0,
   "lines": [{"id": "01", "at": 0.05, "who": "Memur", "gain": 0}],   # at = ilk harfin duyulduğu an
   "sfx":   [{"id": "typewriter", "at": 0.0, "gain": -8}],
   "bed":   {"id": "amb", "gain": -22}}
Girdi: audio/raw/<id>.mp3 + .json (hizalama), audio/sfx/<id>.mp3
Çıktı: audio/raw_mix.wav, audio/mix.wav (-14 LUFS, -1.5 dBTP), audio/zaman.json, audio/subs.srt
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audio_tools import _extract_words_from_alignment, normalize_loudness, words_to_srt  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("timeline", type=Path)
    args = ap.parse_args()
    adir = args.timeline.parent
    tl = json.loads(args.timeline.read_text())
    dur = float(tl["duration"])

    inputs: list[str] = []
    chains: list[str] = []
    words: list[dict] = []

    def add(path: Path, at: float, gain: float, loop: bool = False) -> None:
        if loop:
            inputs.extend(["-stream_loop", "-1", "-i", str(path)])
        else:
            inputs.extend(["-i", str(path)])
        n = sum(1 for x in inputs if x == "-i") - 1
        ms = max(0, round(at * 1000))
        chains.append(
            f"[{n}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
            f"atrim=0:{dur:.3f},adelay={ms}|{ms},volume={gain}dB[a{n}]"
        )

    for ln in tl["lines"]:
        al = json.loads((adir / "raw" / f"{ln['id']}.json").read_text())
        q = al.get("alignment") or {}
        first = next(
            (float(s) for c, s in zip(q.get("characters", []), q.get("character_start_times_seconds", [])) if not c.isspace()),
            0.0,
        )
        shift = float(ln["at"]) - first
        add(adir / "raw" / f"{ln['id']}.mp3", max(0.0, shift), float(ln.get("gain", 0)))
        for w in _extract_words_from_alignment(al, max(0.0, shift), len(words), 0):
            w["who"] = ln.get("who", "")
            w["line"] = ln["id"]
            words.append(w)

    for s in tl.get("sfx", []):
        add(adir / "sfx" / f"{s['id']}.mp3", float(s["at"]), float(s.get("gain", -8)))

    if tl.get("bed"):
        add(adir / "sfx" / f"{tl['bed']['id']}.mp3", 0.0, float(tl["bed"].get("gain", -22)), loop=True)

    n = len(chains)
    mixin = "".join(f"[a{i}]" for i in range(n))
    graph = ";".join(chains) + f";{mixin}amix=inputs={n}:normalize=0:dropout_transition=0,alimiter=limit=0.5:level=false:attack=2:release=60,atrim=0:{dur:.3f},afade=t=out:st={dur - 0.15:.3f}:d=0.15[out]"
    raw_mix = adir / "raw_mix.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", graph, "-map", "[out]", "-ar", "48000", "-c:a", "pcm_s16le", str(raw_mix)],
        check=True,
    )
    res = normalize_loudness(raw_mix, adir / "mix.wav")
    (adir / "zaman.json").write_text(json.dumps({"duration": dur, "words": words}, ensure_ascii=False, indent=1))
    (adir / "subs.srt").write_text(words_to_srt(words, max_words=4, max_chars=26))
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
