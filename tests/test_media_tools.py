"""Real ffmpeg/ffprobe integration tests for core.cli.media and CLI media commands."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from core.cli.media import (
    check_av_sync,
    check_decode,
    check_frame_diff,
    check_loop_seam,
    measure_loudness,
    normalize_loudness,
    trim_breaths,
)
from core.cli.studio import main as cli_main


def _run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


class MediaToolsTests(unittest.TestCase):
    def test_measure_and_normalize_loudness(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            raw_wav = td / "quiet.wav"
            norm_wav = td / "norm.wav"
            _run(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=440:sample_rate=48000:duration=3",
                    "-af",
                    "volume=-26dB",
                    "-c:a",
                    "pcm_s16le",
                    str(raw_wav),
                ]
            )
            before = measure_loudness(raw_wav)
            self.assertFalse(before["passes_r001"])

            rc = cli_main(["loudness", str(raw_wav), "--normalize", str(norm_wav)])
            self.assertEqual(rc, 0)
            after = measure_loudness(norm_wav)
            self.assertTrue(after["passes_r001"], msg=f"R-001 disi sonuc: {after}")

    def test_words_to_srt_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            words_json = td / "words.json"
            srt_out = td / "subs.srt"
            words_json.write_text(
                json.dumps(
                    {
                        "words": [
                            {"w": "Tarih", "start": 0.1, "end": 0.5, "section": "s1"},
                            {"w": "bir", "start": 0.55, "end": 0.8, "section": "s1"},
                            {"w": "gunde", "start": 0.85, "end": 1.2, "section": "s1"},
                            {"w": "olmaz.", "start": 1.25, "end": 1.8, "section": "s1"},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            rc = cli_main(["srt", str(words_json), "-o", str(srt_out)])
            self.assertEqual(rc, 0)
            text = srt_out.read_text(encoding="utf-8")
            self.assertIn("00:00:00,100 --> 00:00:01,800", text)
            self.assertIn("Tarih bir gunde olmaz.", text)

    def test_trim_breaths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            part_wav = td / "part.wav"
            align_json = td / "align.json"
            out_wav = td / "trimmed.wav"
            words_out = td / "words.json"
            cuts_out = td / "cuts.json"

            # [0.0..0.4s] tone 1 + [0.4..1.6s] silence + [1.6..2.0s] tone 2
            _run(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=440:sample_rate=48000:duration=0.4",
                    "-f",
                    "lavfi",
                    "-i",
                    "anullsrc=r=48000:cl=mono:d=1.2",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=520:sample_rate=48000:duration=0.4",
                    "-filter_complex",
                    "[0:a][1:a][2:a]concat=n=3:v=0:a=1[a]",
                    "-map",
                    "[a]",
                    "-c:a",
                    "pcm_s16le",
                    str(part_wav),
                ]
            )

            chars = list("bir iki")
            starts = [0.05, 0.14, 0.24, 0.38, 1.62, 1.72, 1.84]
            ends = [0.13, 0.23, 0.35, 1.60, 1.71, 1.83, 1.95]
            align_json.write_text(
                json.dumps(
                    {
                        "alignment": {
                            "characters": chars,
                            "character_start_times_seconds": starts,
                            "character_end_times_seconds": ends,
                        }
                    }
                ),
                encoding="utf-8",
            )

            res = trim_breaths([(part_wav, align_json)], out_wav, words_out=words_out, cuts_out=cuts_out)
            self.assertEqual(res["cuts_count"], 1)
            self.assertLess(res["after_sec"], res["before_sec"] - 0.8)
            saved_words = json.loads(words_out.read_text(encoding="utf-8"))["words"]
            self.assertEqual([w["word"] for w in saved_words], ["bir", "iki"])
            self.assertLess(saved_words[1]["start"], 0.8)

    def test_qa_tools_and_full_qa_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            raw_wav = td / "raw.wav"
            norm_wav = td / "norm.wav"
            video = td / "sample.mp4"
            report = td / "qa.md"

            _run(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=440:sample_rate=48000:duration=3",
                    "-c:a",
                    "pcm_s16le",
                    str(raw_wav),
                ]
            )
            normalize_loudness(raw_wav, norm_wav)
            _run(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=#1F5F73:s=1080x1920:r=30:d=3",
                    "-i",
                    str(norm_wav),
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-shortest",
                    str(video),
                ]
            )

            dec = check_decode(video)
            self.assertTrue(dec["ok"])
            self.assertEqual((dec["width"], dec["height"]), (1080, 1920))

            diff = check_frame_diff(video)
            self.assertEqual(diff["flicker_count"], 0)

            seam = check_loop_seam(video)
            self.assertTrue(seam["passes_psnr"])

            sync = check_av_sync(video, reference_audio=norm_wav)
            self.assertLessEqual(abs(sync["reference_shift_ms"]), 40.0)

            rc = cli_main(["qa", str(video), "--ref", str(norm_wav), "--loop", "--report", str(report)])
            self.assertEqual(rc, 0)
            self.assertIn("GECTI", report.read_text(encoding="utf-8"))

    def test_safe_zone_and_contact_sheet_cli(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            frame_a = td / "a.png"
            frame_b = td / "b.png"
            sz_out = td / "safe.png"
            sheet_out = td / "sheet.jpg"

            _run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=#F2E8D5:s=1080x1920:d=1", "-frames:v", "1", str(frame_a)])
            _run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=#2E86AB:s=1080x1920:d=1", "-frames:v", "1", str(frame_b)])

            self.assertEqual(cli_main(["safe-zone", str(frame_a), "-o", str(sz_out)]), 0)
            self.assertTrue(sz_out.is_file())

            self.assertEqual(cli_main(["contact-sheet", "-o", str(sheet_out), str(frame_a), str(frame_b), "--cols", "2"]), 0)
            self.assertTrue(sheet_out.is_file())

            info = json.loads(
                subprocess.check_output(
                    ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", str(sheet_out)],
                    text=True,
                )
            )
            self.assertGreater(int(info["streams"][0]["width"]), 640)


if __name__ == "__main__":
    unittest.main()
