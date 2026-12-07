"""Validator, privacy, isolation, and lifecycle tests for the Brain Memory System."""

from __future__ import annotations

import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from repo_fixture import copy_clean_repo

from core.cli.studio import main as cli_main
from core.cli.validate import validate_brain_state, validate_repo

REPO_ROOT = Path(__file__).resolve().parents[1]


class BrainMemoryValidatorTests(unittest.TestCase):
    def test_real_repo_brain_is_valid_with_zero_warnings(self) -> None:
        res = validate_brain_state(REPO_ROOT)
        self.assertTrue(res.ok, msg=f"Beklenmeyen hatalar: {res.errors}")
        self.assertEqual(res.warnings, [], msg=f"Beklenmeyen uyarilar: {res.warnings}")

    def test_rejects_pending_or_missing_fields_in_approved_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            (root / "brain" / "rules" / "workflow.md").write_text(
                "# Kurallar: workflow\n\n"
                "## R-090\n"
                "- durum: pending\n"
                "- alan: workflow\n"
                "- kural: Onaysiz kural sizmamali.\n"
                "- kanit: test\n"
                "- onay: 2026-12-07\n",
                encoding="utf-8",
            )
            (root / "brain" / "decisions.md").write_text(
                "# Proje Kararları\n\n"
                "## D-001\n"
                "- durum: superseded\n"
                "- alan: architecture\n"
                "- karar: Eski karar.\n"
                "- kanit: docs/ARCHITECTURE.md\n"
                "- onay: 2026-12-07\n",
                encoding="utf-8",
            )
            res = validate_repo(root)
            self.assertFalse(res.ok)
            self.assertTrue(any("R-090" in e and "gecersiz onayli durum" in e for e in res.errors))
            self.assertTrue(any("D-001" in e and "yerine_gecen" in e for e in res.errors))

    def test_rejects_duplicate_and_wrong_prefix_across_brain_and_groups(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            (root / "brain" / "decisions.md").write_text(
                "# Proje Kararları\n\n"
                "## R-999\n"
                "- durum: active\n"
                "- kural: Yanlis onek.\n"
                "- kanit: x\n"
                "- onay: 2026-12-07\n",
                encoding="utf-8",
            )
            (root / "brain" / "candidates.md").write_text(
                "# Aday Kurallar\n\n## C-001\n- kural: Ilk C-001.\n- kanit: test\n- tarih: 2026-12-07\n",
                encoding="utf-8",
            )
            (root / "brain" / "rejected.md").write_text(
                "# Reddedilen Öneriler\n\n"
                "## C-001\n"
                "- durum: rejected\n"
                "- oneri: Mukerrer C-001.\n"
                "- kanit: test\n"
                "- tarih: 2026-12-07\n"
                "- ret_tarihi: 2026-12-07\n"
                "- ret_gerekcesi: Test.\n",
                encoding="utf-8",
            )
            res = validate_repo(root)
            self.assertFalse(res.ok)
            self.assertTrue(any("Yanlis kimlik oneki (R-999)" in e for e in res.errors))
            self.assertTrue(any("Mukerrer kimlik C-001" in e for e in res.errors))

    def test_evidence_path_exception_and_global_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            # Karar 6: kanit alaninda repo-goreli grup yolu IZINLI, kural alaninda YASAK.
            (root / "brain" / "preferences.md").write_text(
                "# Zevk Tercihleri\n\n"
                "## P-001\n"
                "- durum: active\n"
                "- alan: style\n"
                "- kural: Aciklama kural metninde kanal yolu tasimaz.\n"
                "- gerekce: Ortak tercih.\n"
                "- kaynak: kullanici-yonergesi\n"
                "- kanit: groups/kanal-d/episodes/001-test/qa.md\n"
                "- aday: dogrudan-onay\n"
                "- onay: 2026-12-07\n",
                encoding="utf-8",
            )
            ok_res = validate_brain_state(root)
            self.assertTrue(ok_res.ok, msg=f"kanit istisnasi calismaliydi: {ok_res.errors}")

            # Kural metnine grup yolu yazilirsa reddedilmeli.
            (root / "brain" / "preferences.md").write_text(
                "# Zevk Tercihleri\n\n"
                "## P-001\n"
                "- durum: active\n"
                "- alan: style\n"
                "- kural: groups/kanal-d/ yolunu kullan.\n"
                "- kanit: groups/kanal-d/episodes/001-test/qa.md\n"
                "- onay: 2026-12-07\n",
                encoding="utf-8",
            )
            bad_res = validate_brain_state(root)
            self.assertFalse(bad_res.ok)
            self.assertTrue(any("global alanda aktif grup yolu yasagi" in e for e in bad_res.errors))

    def test_rejects_sensitive_pii_secrets_and_personal_paths_even_in_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            google_key = "AIza" + "SyB1234567890abcdefghijklmnopqrstuv"
            bearer_tok = "Bearer " + "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9"
            personal_path = "/" + "home/deneme/gizli.txt"
            (root / "brain" / "preferences.md").write_text(
                "# Zevk Tercihleri\n\n"
                "## P-001\n"
                "- durum: active\n"
                "- kural: Iletisim deneme@example.org ve +90 555 123 45 67 veya TR120001000200030004000506.\n"
                f"- gerekce: {google_key} {bearer_tok}\n"
                f"- kanit: {personal_path}\n"
                "- onay: 2026-12-07\n",
                encoding="utf-8",
            )
            res = validate_repo(root)
            self.assertFalse(res.ok)
            joined = "\n".join(res.errors)
            self.assertIn("email", joined)
            self.assertIn("tr-phone", joined)
            self.assertIn("tr-iban", joined)
            self.assertIn("google-api", joined)
            self.assertIn("bearer-token", joined)
            self.assertIn("kisisel mutlak yol", joined)

    def test_group_brain_section_and_candidate_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            brain_path = root / "groups" / "kanal-d" / "BRAIN.md"
            brain_path.write_text(
                "# Grup İkinci Beyni — Kanal D\n\n"
                "## Aktif Kayıtlar\n\n"
                "## G-001\n"
                "- durum: active\n"
                "- tur: ders\n"
                "- kural: Altyazi alt guvenli alan ustunde kalir.\n"
                "- kanit: groups/kanal-d/BRAND.md\n"
                "- onay: 2026-12-07\n\n"
                "## Bekleyen Adaylar\n\n"
                "## G-002\n"
                "- durum: active\n"
                "- tur: ders\n"
                "- kural: Yanlis bolumde G-002.\n"
                "- kanit: test\n"
                "- onay: 2026-12-07\n\n"
                "## GC-001\n"
                "- durum: pending\n"
                "- tur: tercih\n"
                "- oneri: Yeni gece tonu adayi.\n"
                "- kanit: test\n"
                "- tarih: 2026-12-07\n\n"
                "## Reddedilenler\n\n"
                "## GC-001\n"
                "- durum: rejected\n"
                "- oneri: Mukerrer GC-001.\n"
                "- ret_tarihi: 2026-12-07\n"
                "- ret_gerekcesi: Test.\n",
                encoding="utf-8",
            )
            res = validate_repo(root)
            self.assertFalse(res.ok)
            self.assertTrue(any("G-002" in e and "bekleyen/reddedilen bolumde olamaz" in e for e in res.errors))
            self.assertTrue(any("Mukerrer grup aday kimligi GC-001" in e for e in res.errors))


def _run_cli(args: list[str]) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli_main(args)
    return rc, out.getvalue(), err.getvalue()


class BrainMemoryCliTests(unittest.TestCase):
    def test_propose_pending_approve_reject_and_context_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            watched = [
                root / "groups" / "kanal-a" / "BRAIN.md",
                root / "groups" / "kanal-b" / "BRAIN.md",
            ]
            before = {p: p.read_bytes() for p in watched}

            # 1) Global ve grup adayi ekle
            rc, out, err = _run_cli(
                [
                    "--root",
                    str(root),
                    "brain",
                    "propose",
                    "--scope",
                    "global",
                    "--target",
                    "decisions",
                    "--type",
                    "karar",
                    "--text",
                    "Tum ajanlar ayni repo-ici hafiza dosyalarini kullanir.",
                    "--rationale",
                    "Model-bagimsizlik ve git denetimi",
                    "--source",
                    "kullanici-yonergesi",
                    "--evidence",
                    "groups/kanal-d/BRAND.md",
                    "--tags",
                    "mimari,hafiza",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            cid = re.search(r"\bC-\d+", out).group(0)

            rc, out, err = _run_cli(
                [
                    "--root",
                    str(root),
                    "brain",
                    "propose",
                    "--scope",
                    "group:kanal-d",
                    "--type",
                    "ders",
                    "--text",
                    "Gece sahnelerinde altin parcacik yogunlugu dusuk tutulur.",
                    "--rationale",
                    "Okunabilirlik korunur",
                    "--source",
                    "retro",
                    "--evidence",
                    "groups/kanal-d/BRAND.md",
                    "--tags",
                    "gorsel,parcacik",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            self.assertIn("GC-001", out)

            # 2) Pending ikisini birden gostermeli (Karar 4)
            rc, out, err = _run_cli(["--root", str(root), "brain", "pending", "--json"])
            self.assertEqual(rc, 0, msg=err)
            pdata = json.loads(out)["pending"]
            pids = {item["id"] for item in pdata}
            self.assertIn(cid, pids)
            self.assertIn("GC-001", pids)

            # 3) Onaysiz adaylar henuz context icinde aktif kural olarak cikmamali
            rc, out, err = _run_cli(
                ["--root", str(root), "brain", "context", "--group", "kanal-d", "--json"]
            )
            self.assertEqual(rc, 0, msg=err)
            ctx = json.loads(out)
            ctx_dump = json.dumps(ctx, ensure_ascii=False)
            self.assertNotIn("Tum ajanlar ayni repo-ici hafiza", ctx_dump)
            self.assertNotIn("altin parcacik yogunlugu", ctx_dump)
            # Diger gruplar asla context icinde olmamali
            # kelime siniri: "kanal-bagimsiz" gibi kural metinleri grup adi sayilmaz
            self.assertNotRegex(ctx_dump, r"kanal-[abc]\b")

            # 4) Global ve grup adayini onayla; eski aday silinmeden approved isaretlenmeli; kanit sizmamali
            rc, out, err = _run_cli(["--root", str(root), "brain", "approve", cid])
            self.assertEqual(rc, 0, msg=err)
            self.assertIn("D-001", out)
            cand_text = (root / "brain" / "candidates.md").read_text(encoding="utf-8")
            self.assertIn(f"## {cid}", cand_text)
            self.assertIn("yerine_gecen: D-001", cand_text)

            rc, out, err = _run_cli(
                ["--root", str(root), "brain", "approve", "GC-001", "--group", "kanal-d"]
            )
            self.assertEqual(rc, 0, msg=err)
            self.assertIn("G-001", out)

            rc, out, err = _run_cli(
                ["--root", str(root), "brain", "context", "--group", "kanal-d", "--json"]
            )
            self.assertEqual(rc, 0, msg=err)
            ctx = json.loads(out)
            ctx_dump = json.dumps(ctx, ensure_ascii=False)
            self.assertIn("D-001", ctx_dump)
            self.assertIn("G-001", ctx_dump)
            self.assertNotIn("groups/kanal-d/BRAND.md", ctx_dump)  # kanit alani baglama sizmaz

            # 5) Yeni aday onerip reddet: ID'si korunmali ve benzeri tekrar onerilememeli
            rc, out, err = _run_cli(
                [
                    "--root",
                    str(root),
                    "brain",
                    "propose",
                    "--scope",
                    "global",
                    "--target",
                    "rules/story",
                    "--text",
                    "Her sahne gecisinde siyah ekran kullanilir.",
                    "--rationale",
                    "Ret testi",
                    "--source",
                    "retro",
                    "--evidence",
                    "test",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            rid = re.search(r"\bC-\d+", out).group(0)
            self.assertNotEqual(rid, cid)

            rc, out, err = _run_cli(
                [
                    "--root",
                    str(root),
                    "brain",
                    "reject",
                    rid,
                    "--reason",
                    "Test amacli reddedildi",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            self.assertIn(rid, (root / "brain" / "rejected.md").read_text(encoding="utf-8"))

            rc, out, err = _run_cli(
                [
                    "--root",
                    str(root),
                    "brain",
                    "propose",
                    "--scope",
                    "global",
                    "--target",
                    "rules/story",
                    "--text",
                    "Her sahne gecisinde siyah ekran kullanilir.",
                    "--rationale",
                    "Tekrar testi",
                    "--source",
                    "retro",
                    "--evidence",
                    "test",
                ]
            )
            self.assertNotEqual(rc, 0)
            self.assertIn(rid, err)

            for p, content in before.items():
                self.assertEqual(p.read_bytes(), content)

    def test_direct_approve_supersede_deprecate_and_move(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")

            # Karar 5: cakisma yoksa --direct ile ikinci onay olmadan kaydet
            rc, out, err = _run_cli(
                [
                    "--root",
                    str(root),
                    "brain",
                    "approve",
                    "--direct",
                    "--scope",
                    "global",
                    "--target",
                    "preferences",
                    "--text",
                    "Oturum sonu ozetleri kisa madde listesi halinde sunulur.",
                    "--rationale",
                    "Hizli okunabilirlik tercihi",
                    "--evidence",
                    "oturum-talimati",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            self.assertIn("P-001", out)

            # Cakisma varsa --direct REDDETMELI
            rc, out, err = _run_cli(
                [
                    "--root",
                    str(root),
                    "brain",
                    "approve",
                    "--direct",
                    "--scope",
                    "global",
                    "--target",
                    "preferences",
                    "--text",
                    "Oturum sonu ozetleri kisa madde listesi olarak verilir.",
                    "--rationale",
                    "Cakisma testi",
                    "--evidence",
                    "oturum-talimati",
                ]
            )
            self.assertNotEqual(rc, 0)
            self.assertIn("P-001", err)

            # Supersede: R-001 silinmez, yeni R-NNN eklenir
            rc, out, err = _run_cli(
                [
                    "--root",
                    str(root),
                    "brain",
                    "supersede",
                    "R-001",
                    "--text",
                    "Yayin ses seviyesi -14 LUFS (+/-0.5 LU) ve en fazla -1.5 dBTP olmalidir.",
                    "--rationale",
                    "Daha siki loudness toleransi",
                    "--evidence",
                    "groups/kanal-a/episodes/001-test/qa.md",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            m_sup = re.search(r"(R-\d+)", out.split("->")[-1])
            self.assertIsNotNone(m_sup)
            sup_id = m_sup.group(1)
            audio_text = (root / "brain" / "rules" / "audio.md").read_text(encoding="utf-8")
            self.assertIn("## R-001", audio_text)
            self.assertIn("durum: superseded", audio_text)
            self.assertIn(f"yerine_gecen: {sup_id}", audio_text)

            rc, out, err = _run_cli(["--root", str(root), "brain", "context", "--stage", "audio", "--json"])
            self.assertEqual(rc, 0, msg=err)
            audio_ids = {r["id"] for r in json.loads(out)["stage"]["rules"]}
            self.assertNotIn("R-001", audio_ids)
            self.assertIn(sup_id, audio_ids)

            # Move: P-001 preferences -> rules/workflow (gecmisi koruyarak)
            rc, out, err = _run_cli(
                [
                    "--root",
                    str(root),
                    "brain",
                    "move",
                    "P-001",
                    "--to",
                    "rules/workflow",
                    "--reason",
                    "Surec kurali olarak workflow altina tasindi",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            m_mov = re.search(r"brain/rules/workflow\.md#(R-\d+)", out)
            self.assertIsNotNone(m_mov)
            moved_id = m_mov.group(1)
            pref_text = (root / "brain" / "preferences.md").read_text(encoding="utf-8")
            self.assertIn("durum: moved", pref_text)
            self.assertIn(f"yerine_gecen: brain/rules/workflow.md#{moved_id}", pref_text)

            # Deprecate: yeni tasinan kayit silinmeden deprecated edilir ve context disina cikar
            rc, out, err = _run_cli(
                [
                    "--root",
                    str(root),
                    "brain",
                    "deprecate",
                    moved_id,
                    "--reason",
                    "Yeni rapor sablonuyla gereksiz kaldi",
                ]
            )
            self.assertEqual(rc, 0, msg=err)
            wf_text = (root / "brain" / "rules" / "workflow.md").read_text(encoding="utf-8")
            self.assertIn("durum: deprecated", wf_text)

            rc, out, err = _run_cli(["--root", str(root), "brain", "search", "ozetleri", "--include-inactive"])
            self.assertEqual(rc, 0, msg=err)
            self.assertIn(moved_id, out)

            self.assertTrue(validate_brain_state(root).ok)

    def test_r004_r006_in_workflow_and_cross_agent_skill_unity(self) -> None:
        wf_text = (REPO_ROOT / "brain" / "rules" / "workflow.md").read_text(encoding="utf-8")
        story_text = (REPO_ROOT / "brain" / "rules" / "story.md").read_text(encoding="utf-8")
        pub_text = (REPO_ROOT / "brain" / "rules" / "publish.md").read_text(encoding="utf-8")

        self.assertIn("## R-004", wf_text)
        self.assertIn("## R-006", wf_text)
        self.assertNotIn("## R-004", story_text)
        self.assertNotIn("## R-006", pub_text)

        # Her oturumda R-004 ve R-006 brain context ile yuklenmeli
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo", with_groups=False)
            rc, out, err = _run_cli(["--root", str(root), "brain", "context", "--json"])
        self.assertEqual(rc, 0, msg=err)
        wf_ids = {r["id"] for r in json.loads(out)["global"]["workflow_rules"]}
        self.assertTrue({"R-004", "R-006"}.issubset(wf_ids), msg=wf_ids)

        # Claude Code, Antigravity (Gemini), Codex ve Agents ayni ortak skill dosyasina bagli
        canonical = (REPO_ROOT / "skills" / "brain-memory" / "SKILL.md").resolve()
        self.assertTrue(canonical.is_file())
        for agent_dir in (".claude", ".gemini", ".codex", ".agents"):
            resolved = (REPO_ROOT / agent_dir / "skills" / "brain-memory" / "SKILL.md").resolve()
            self.assertEqual(resolved, canonical)

    def test_channel_switch_context_has_no_cross_leak(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")

            rc1, out1, err1 = _run_cli(
                ["--root", str(root), "brain", "context", "--group", "kanal-c", "--json"]
            )
            self.assertEqual(rc1, 0, msg=err1)
            d1 = json.loads(out1)
            self.assertEqual(d1["group"]["id"], "kanal-c")
            s1 = json.dumps(d1["group"], ensure_ascii=False)
            self.assertNotIn("kanal-d", s1)
            self.assertNotIn("kanal-a", s1)
            self.assertNotIn("kanal-b", s1)

            rc2, out2, err2 = _run_cli(
                ["--root", str(root), "brain", "context", "--group", "kanal-d", "--json"]
            )
            self.assertEqual(rc2, 0, msg=err2)
            d2 = json.loads(out2)
            self.assertEqual(d2["group"]["id"], "kanal-d")
            s2 = json.dumps(d2["group"], ensure_ascii=False)
            self.assertNotIn("kanal-c", s2)
            self.assertNotIn("kanal-a", s2)
            self.assertNotIn("kanal-b", s2)


if __name__ == "__main__":
    unittest.main()
