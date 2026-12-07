#!/usr/bin/env python3
"""ElevenLabs cümle bazlı TTS (stdlib).

Kullanım:
  python3 core/cli/media/eleven_tts.py <bolum>/audio/lines.json --env-file <yol/.env>

lines.json: {"model": "...", "voices": {"Memur": "<voice_id>"}, "lines": [{"id": "01", "who": "Memur", "text": "..."}]}
Her satır için audio/raw/<id>.mp3 + audio/raw/<id>.json (karakter hizalaması) yazar.
Var olan dosya ASLA yeniden üretilmez (ücretli ses kuralı). Anahtar ELEVENLABS_API_KEY ortam değişkeninden
veya --env-file içinden okunur; hiçbir yere yazılmaz.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.request
from pathlib import Path


def load_key(env_file: str | None) -> str:
    key = os.environ.get("ELEVENLABS_API_KEY", "")
    if not key and env_file:
        for line in Path(env_file).read_text().splitlines():
            if line.startswith("ELEVENLABS_API_KEY="):
                key = line.split("=", 1)[1].strip().strip("\"'")
    if not key:
        sys.exit("ELEVENLABS_API_KEY bulunamadi")
    return key


def tts(key: str, voice: str, text: str, model: str, settings: dict) -> dict:
    body = json.dumps({"text": text, "model_id": model, "voice_settings": settings}).encode()
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128",
        data=body,
        headers={"xi-api-key": key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("lines", type=Path)
    ap.add_argument("--env-file")
    args = ap.parse_args()
    doc = json.loads(args.lines.read_text())
    raw = args.lines.parent / "raw"
    raw.mkdir(exist_ok=True)
    key = load_key(args.env_file)
    model = doc.get("model", "eleven_multilingual_v2")
    base = {"stability": 0.4, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True}
    for ln in doc["lines"]:
        mp3 = raw / f"{ln['id']}.mp3"
        if mp3.exists():
            print("var, atlandi:", mp3.name)
            continue
        settings = {**base, **doc.get("settings", {}).get(ln["who"], {}), **ln.get("settings", {})}
        res = tts(key, doc["voices"][ln["who"]], ln["text"], model, settings)
        mp3.write_bytes(base64.b64decode(res["audio_base64"]))
        (raw / f"{ln['id']}.json").write_text(json.dumps({"alignment": res.get("alignment")}, ensure_ascii=False))
        print("uretildi:", mp3.name, ln["who"], ln["text"])


if __name__ == "__main__":
    main()
