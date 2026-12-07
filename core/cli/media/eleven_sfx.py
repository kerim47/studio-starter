#!/usr/bin/env python3
"""ElevenLabs ses efekti üretimi (stdlib).

Kullanım:
  python3 core/cli/media/eleven_sfx.py <bolum>/audio/sfx.json --env-file <yol/.env>

sfx.json: {"sfx": [{"id": "typewriter", "prompt": "...", "dur": 2.0}]}
audio/sfx/<id>.mp3 yazar. Var olan dosya yeniden üretilmez (ücretli ses kuralı).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from eleven_tts import load_key  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("spec", type=Path)
    ap.add_argument("--env-file")
    args = ap.parse_args()
    out = args.spec.parent / "sfx"
    out.mkdir(exist_ok=True)
    key = load_key(args.env_file)
    for s in json.loads(args.spec.read_text())["sfx"]:
        dst = out / f"{s['id']}.mp3"
        if dst.exists():
            print("var, atlandi:", dst.name)
            continue
        body = json.dumps(
            {"text": s["prompt"], "duration_seconds": s["dur"], "prompt_influence": s.get("influence", 0.5)}
        ).encode()
        req = urllib.request.Request(
            "https://api.elevenlabs.io/v1/sound-generation?output_format=mp3_44100_128",
            data=body,
            headers={"xi-api-key": key, "Content-Type": "application/json"},
        )
        for _ in range(2):
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    dst.write_bytes(r.read())
                print("uretildi:", dst.name)
                break
            except urllib.error.HTTPError as e:
                print("HATA", dst.name, e.code, e.read()[:200])
                time.sleep(5)


if __name__ == "__main__":
    main()
