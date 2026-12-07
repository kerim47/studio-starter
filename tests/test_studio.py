"""Unit and anti-drift integration tests for media-studio."""

from __future__ import annotations

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from repo_fixture import copy_clean_repo

from core.cli.simple_yaml import dump_yaml, load_yaml, parse_frontmatter
from core.cli.studio import main as cli_main
from core.cli.validate import validate_repo

REPO_ROOT = Path(__file__).resolve().parents[1]


class SimpleYamlTests(unittest.TestCase):
    def test_roundtrip_nested_and_special_strings(self) -> None:
        sample = {
            "schema": "rota.post/v1",
            "group": "@kanal-a",
            "publish_at": "2026-12-10T20:00:00+03:00",
            "url": "https://example.com:8443/path",
            "enabled": True,
            "count": 3,
            "tags": ["tarih", "kisa-video"],
            "description": "Birinci satir\nIkinci satir",
            "platforms": {
                "youtube": {"privacy": "public"},
                "tiktok": {"mode": "draft", "privacy": "SELF_ONLY"},
            },
        }
        dumped = dump_yaml(sample)
        reloaded = load_yaml(dumped)
        self.assertEqual(reloaded, sample)

    def test_inline_list_comments_and_list_of_dicts(self) -> None:
        text = """
# baslik yorumu
items: [bir, iki, true, 42] # satir sonu yorum
records:
  - name: ilk # yorum
    enabled: false
  - name: "ikinci: ozel"
    enabled: true
"""
        parsed = load_yaml(text)
        self.assertEqual(parsed["items"], ["bir", "iki", True, 42])
        self.assertEqual(
            parsed["records"],
            [
                {"name": "ilk", "enabled": False},
                {"name": "ikinci: ozel", "enabled": True},
            ],
        )

    def test_frontmatter(self) -> None:
        md = "---\nname: ornek\ndescription: \"Aciklama: test\"\n---\n# Govde\n"
        fm, body = parse_frontmatter(md)
        self.assertEqual(fm["name"], "ornek")
        self.assertEqual(fm["description"], "Aciklama: test")
        self.assertIn("# Govde", body)


class RepoValidationTests(unittest.TestCase):
    def test_real_repo_is_valid(self) -> None:
        res = validate_repo(REPO_ROOT)
        self.assertTrue(res.ok, msg=f"Beklenmeyen hatalar: {res.errors}")

    def test_profile_dir_allowed_at_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            (root / "profile").mkdir(exist_ok=True)
            (root / "profile" / "PROFILE.md").write_text("# Profil\n", encoding="utf-8")
            res = validate_repo(root)
            self.assertTrue(res.ok, msg=res.errors)

    def test_rejects_state_overflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            (root / "STATE.md").write_text("\n".join(["satir"] * 85) + "\n", encoding="utf-8")
            res = validate_repo(root)
            self.assertFalse(res.ok)
            self.assertTrue(any("STATE.md" in e for e in res.errors))

    def test_rejects_stray_root_markdown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            (root / "GEZICI_NOT.md").write_text("# Rastgele\n", encoding="utf-8")
            res = validate_repo(root)
            self.assertFalse(res.ok)
            self.assertTrue(any("GEZICI_NOT.md" in e for e in res.errors))

    def test_rejects_oversized_bridge_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            extra = "\n".join([f"- satir {i}" for i in range(35)])
            (root / "CLAUDE.md").write_text(f"AGENTS.md STATE.md\n{extra}\n", encoding="utf-8")
            res = validate_repo(root)
            self.assertFalse(res.ok)
            self.assertTrue(any("CLAUDE.md" in e for e in res.errors))

    def test_rejects_personal_path_and_vendor_model_in_skills(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            skill_file = root / "skills" / "video-qa" / "SKILL.md"
            orig = skill_file.read_text(encoding="utf-8")
            skill_file.write_text(
                orig + "\nYol: /" + "home/deneme/dosya\nModel: " + "Opus\n",
                encoding="utf-8",
            )
            res = validate_repo(root)
            self.assertFalse(res.ok)
            self.assertTrue(any("Kisisel mutlak yol" in e for e in res.errors))
            self.assertTrue(any("Model bagimsizligi" in e for e in res.errors))

    def test_rejects_duplicate_rule_id(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            (root / "brain" / "rules" / "qa.md").write_text(
                "# Kurallar: qa\n\n## R-001\n- kural: mukerrer\n",
                encoding="utf-8",
            )
            res = validate_repo(root)
            self.assertFalse(res.ok)
            self.assertTrue(any("R-001" in e for e in res.errors))

    def test_rejects_package_json_and_bad_platform_in_group(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            rc = cli_main(["--root", str(root), "new-group", "pilot-grup", "--name", "Pilot Grup"])
            self.assertEqual(rc, 0)
            (root / "groups" / "pilot-grup" / "package.json").write_text("{}\n", encoding="utf-8")
            gyaml = root / "groups" / "pilot-grup" / "GROUP.yaml"
            gdata = load_yaml(gyaml.read_text(encoding="utf-8"))
            gdata["platforms"]["snapchat"] = {"enabled": True}
            gyaml.write_text(dump_yaml(gdata), encoding="utf-8")
            res = validate_repo(root)
            self.assertFalse(res.ok)
            self.assertTrue(any("package.json" in e for e in res.errors))
            self.assertTrue(any("gecersiz platform" in e for e in res.errors))

    def test_rejects_bad_rota_schema(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            self.assertEqual(
                cli_main(["--root", str(root), "new-group", "test-grup", "--name", "Test Grup"]),
                0,
            )
            self.assertEqual(
                cli_main(["--root", str(root), "new-episode", "test-grup", "ilk", "--title", "Ilk"]),
                0,
            )
            rota_path = root / "groups" / "test-grup" / "episodes" / "001-ilk" / "publish" / "rota.yaml"
            rota_path.write_text("schema: wrong/v0\ngroup: test\ntitle: x\npublish_at: draft\n", encoding="utf-8")
            res = validate_repo(root)
            self.assertFalse(res.ok)
            self.assertTrue(any("rota.post/v1" in e for e in res.errors))

    def test_rejects_env_personal_doc_and_secret_token(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            (root / "sandbox" / ".env").write_text("KEY=1\n", encoding="utf-8")
            (root / "sandbox" / "OgrenciBelgesi.pdf").write_text("pdf", encoding="utf-8")
            (root / "sandbox" / "leak.txt").write_text("sk-ant-" + "A" * 24 + "\n", encoding="utf-8")
            res = validate_repo(root)
            self.assertFalse(res.ok)
            self.assertTrue(any(".env" in e for e in res.errors))
            self.assertTrue(any("OgrenciBelgesi.pdf" in e for e in res.errors))
            self.assertTrue(any("Gizli anahtar" in e for e in res.errors))

    def test_rejects_invalid_engine_in_group(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            self.assertEqual(
                cli_main(["--root", str(root), "new-group", "bad-eng", "--name", "Bad Eng"]),
                0,
            )
            gyaml = root / "groups" / "bad-eng" / "GROUP.yaml"
            gdata = load_yaml(gyaml.read_text(encoding="utf-8"))
            gdata["engine"] = "unknown-tool"
            gyaml.write_text(dump_yaml(gdata), encoding="utf-8")
            res = validate_repo(root)
            self.assertFalse(res.ok)
            self.assertTrue(any("gecersiz engine" in e for e in res.errors))


def _status(root: Path) -> str:
    out = io.StringIO()
    with mock.patch.dict(os.environ), contextlib.redirect_stdout(out):
        os.environ.pop("MEDIA_STUDIO_KANALLAR", None)
        assert cli_main(["--root", str(root), "status"]) == 0
    return out.getvalue()


class CliWorkflowTests(unittest.TestCase):
    def test_status_prompts_onboarding_without_profile(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo", with_groups=False)
            self.assertIn("studio-onboarding", _status(root).splitlines()[0])
            (root / "profile").mkdir(exist_ok=True)
            (root / "profile" / "PROFILE.md").write_text("# Profil\n", encoding="utf-8")
            self.assertNotIn("studio-onboarding", _status(root))

    def test_status_silent_about_onboarding_when_channels_exist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            self.assertNotIn("studio-onboarding", _status(root))

    def test_fresh_starter_does_not_adopt_sibling_channels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo", with_groups=False)
            (Path(tmp) / "kanallar" / "baskasinin-kanali").mkdir(parents=True)
            (root / ".starter-export").write_text("x\n", encoding="utf-8")
            out = _status(root)
            self.assertFalse((root / "groups").is_symlink())
            self.assertNotIn("baskasinin-kanali", out)
            (root / "profile").mkdir(exist_ok=True)
            (root / "profile" / "PROFILE.md").write_text("# Profil\n", encoding="utf-8")
            _status(root)
            self.assertTrue((root / "groups").is_symlink())

    def test_end_to_end_group_episode_pack_and_archive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            self.assertEqual(
                cli_main(
                    [
                        "--root",
                        str(root),
                        "new-group",
                        "tarih-atolyesi",
                        "--name",
                        "Tarih Atölyesi",
                        "--rota",
                        "@tarihatolyesi",
                        "--platforms",
                        "youtube,instagram,tiktok",
                    ]
                ),
                0,
            )
            self.assertEqual(
                cli_main(
                    [
                        "--root",
                        str(root),
                        "new-episode",
                        "tarih-atolyesi",
                        "tunel-hikayesi",
                        "--title",
                        "İstanbul Tünel (1875)",
                    ]
                ),
                0,
            )

            pub_dir = root / "groups" / "tarih-atolyesi" / "episodes" / "001-tunel-hikayesi" / "publish"
            (pub_dir / "youtube.md").write_text(
                "# YouTube\n\n- Baslik: İstanbul Tünel (1875)\n- Aciklama: Kaynaklı kısa tarih.\n- Etiketler: tarih, istanbul\n- Ilk Yorum: Sizce sıradaki hangi yapı olsun?\n",
                encoding="utf-8",
            )
            (pub_dir / "instagram.md").write_text(
                "# IG\n\n- Caption: 1875 İstanbul Tünel hikâyesi #tarih\n",
                encoding="utf-8",
            )
            (pub_dir / "tiktok.md").write_text(
                "# TT\n\n- Caption: Dünyanın en eski 2. metrosu #tarih\n",
                encoding="utf-8",
            )

            self.assertEqual(
                cli_main(
                    [
                        "--root",
                        str(root),
                        "pack-rota",
                        "tarih-atolyesi",
                        "001-tunel-hikayesi",
                        "--publish-at",
                        "draft",
                        "--media",
                        "final.mp4",
                    ]
                ),
                0,
            )
            rota_doc = load_yaml((pub_dir / "rota.yaml").read_text(encoding="utf-8"))
            self.assertEqual(rota_doc["schema"], "rota.post/v1")
            self.assertEqual(rota_doc["group"], "@tarihatolyesi")
            self.assertEqual(rota_doc["accounts"], ["youtube", "instagram", "tiktok"])
            self.assertEqual(rota_doc["publish_at"], "draft")
            self.assertEqual(rota_doc["tags"], ["tarih", "istanbul"])

            self.assertEqual(cli_main(["--root", str(root), "status"]), 0)

            state_path = root / "STATE.md"
            bullets = "\n".join([f"- 2026-12-06: Madde {i}" for i in range(15)])
            state_path.write_text(
                "# STATE\n\n## Son Gelişmeler\n" + bullets + "\n\n## Sıradaki Adımlar\n1. Test\n",
                encoding="utf-8",
            )
            self.assertEqual(
                cli_main(["--root", str(root), "archive-state", "--month", "2026-12", "--keep", "5"]),
                0,
            )
            self.assertIn("Madde 0", (root / "docs" / "log" / "2026-12.md").read_text(encoding="utf-8"))

    def test_ai_video_group_isolation_and_scaffolding(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            self.assertEqual(
                cli_main(
                    [
                        "--root",
                        str(root),
                        "new-group",
                        "sinema-ai",
                        "--name",
                        "Sinema AI",
                        "--engine",
                        "ai-video",
                        "--engine-tool",
                        "higgsfield",
                    ]
                ),
                0,
            )
            self.assertEqual(
                cli_main(
                    [
                        "--root",
                        str(root),
                        "new-episode",
                        "sinema-ai",
                        "ilk-klip",
                        "--title",
                        "İlk Klip",
                    ]
                ),
                0,
            )
            ep_dir = root / "groups" / "sinema-ai" / "episodes" / "001-ilk-klip"
            shots_md = ep_dir / "prompts" / "shots.md"
            self.assertTrue(shots_md.is_file())
            self.assertIn("higgsfield", shots_md.read_text(encoding="utf-8"))
            self.assertTrue((ep_dir / "clips").is_dir())
            self.assertFalse((root / "groups" / "sinema-ai" / "package.json").exists())
            self.assertTrue(validate_repo(root).ok)

    def test_rejects_cross_group_reference(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            bad_note = root / "groups" / "kanal-c" / "BRAIN.md"
            bad_note.write_text(
                bad_note.read_text(encoding="utf-8") + "\nBakiniz: groups/kanal-d/BRAND.md\n",
                encoding="utf-8",
            )
            bad_rel = root / "groups" / "kanal-d" / "BRAIN.md"
            bad_rel.write_text(
                bad_rel.read_text(encoding="utf-8") + "\nImport: ../kanal-a/BRAND.md\n",
                encoding="utf-8",
            )
            bad_res = root / "brain" / "research" / "2026-12-07-leak.md"
            bad_res.write_text(
                "---\ntopic: \"Sizin\"\ndate: \"2026-12-07\"\nverification: draft\nsources:\n  - \"https://example.org\"\n---\n"
                "Ref: groups/kanal-b/BRAND.md\n",
                encoding="utf-8",
            )
            res = validate_repo(root)
            self.assertFalse(res.ok)
            self.assertTrue(any("kanal-c/BRAIN.md" in e and "Capraz kanal izolasyonu" in e for e in res.errors))
            self.assertTrue(any("kanal-d/BRAIN.md" in e and "Capraz kanal izolasyonu" in e for e in res.errors))
            self.assertTrue(any("Ortak arastirma izolasyonu" in e for e in res.errors))

    def test_research_pool_cli_and_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            # Bos sablon dogrudan 'verified' olarak acilamaz.
            rc_bad = cli_main(
                [
                    "--root",
                    str(root),
                    "new-research",
                    "gece-sessizligi",
                    "--topic",
                    "Gece Sessizliği",
                    "--verification",
                    "verified",
                ]
            )
            self.assertNotEqual(rc_bad, 0)

            rc = cli_main(
                [
                    "--root",
                    str(root),
                    "new-research",
                    "gece-sessizligi",
                    "--topic",
                    "Gece Sessizliği ve Uyku Döngüsü",
                    "--verification",
                    "draft",
                    "--source",
                    "https://www.sleepfoundation.org/ [D: sf-1]",
                    "--tags",
                    "uyku,psikoloji",
                ]
            )
            self.assertEqual(rc, 0)
            created = list((root / "brain" / "research").glob("*-gece-sessizligi.md"))
            self.assertEqual(len(created), 1)
            rfile = created[0]
            self.assertTrue(validate_repo(root).ok)

            # Gercek [D:] ve verified_at/verified_by olmadan 'verified' yapilirsa KALMALI.
            rfile.write_text(
                "---\nid: x\ntopic: \"Gece\"\ndate: \"2026-12-07\"\nverification: verified\nsources:\n  - \"Birincil kaynak eklenecek [V]\"\n---\n# Gece\n",
                encoding="utf-8",
            )
            res_unverified = validate_repo(root)
            self.assertFalse(res_unverified.ok)
            self.assertTrue(any("yer tutucu" in e for e in res_unverified.errors))
            self.assertTrue(any("verified_at" in e for e in res_unverified.errors))
            self.assertTrue(any("verified_by" in e for e in res_unverified.errors))
            self.assertTrue(any("[D: ...]" in e for e in res_unverified.errors))

            # Gercek URL/[D:], verified_at, verified_by ve govdede [D:] eklenince GECMELI.
            rfile.write_text(
                "---\nid: x\ntopic: \"Gece\"\ndate: \"2026-12-07\"\nverification: verified\n"
                "verified_at: \"2026-12-07\"\nverified_by: \"Arastirmaci\"\n"
                "sources:\n  - \"https://www.sleepfoundation.org/how-sleep-works [D: sf-1]\"\n---\n"
                "# Gece\n- [D: sf-1] Insan uykusu 90 dakikalik dongulerden olusur.\n",
                encoding="utf-8",
            )
            self.assertTrue(validate_repo(root).ok, msg=f"Hatalar: {validate_repo(root).errors}")

    def test_new_channel_preserves_existing_groups(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_clean_repo(Path(tmp) / "repo")
            watched = [
                root / "groups" / "kanal-a" / "GROUP.yaml",
                root / "groups" / "kanal-a" / "BRAND.md",
                root / "groups" / "kanal-b" / "GROUP.yaml",
                root / "groups" / "kanal-b" / "BRAND.md",
                root / "groups" / "kanal-c" / "GROUP.yaml",
                root / "groups" / "kanal-d" / "GROUP.yaml",
                root / "groups" / "kanal-d" / "BRAND.md",
            ]
            before = {p: p.read_bytes() for p in watched}

            self.assertEqual(
                cli_main(
                    [
                        "--root",
                        str(root),
                        "new-group",
                        "belgesel-higgs",
                        "--name",
                        "Belgesel AI",
                        "--engine",
                        "ai-video",
                        "--engine-tool",
                        "higgsfield",
                    ]
                ),
                0,
            )
            self.assertEqual(
                cli_main(
                    [
                        "--root",
                        str(root),
                        "new-episode",
                        "kanal-d",
                        "gece-nefesi",
                        "--title",
                        "Gece Nefesi",
                    ]
                ),
                0,
            )
            for p, content in before.items():
                self.assertEqual(p.read_bytes(), content, msg=f"Beklenmeyen degisiklik: {p}")
            self.assertTrue(validate_repo(root).ok)


if __name__ == "__main__":
    unittest.main()
