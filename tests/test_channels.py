"""Kanal icerikleri depo disindayken CLI ve dogrulayici davranisi."""

from __future__ import annotations

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from repo_fixture import copy_clean_repo

from core.cli.studio import main as cli_main
from core.cli.validate import validate_repo


def _run(args: list[str], kanallar: Path) -> tuple[int, str]:
    err = io.StringIO()
    with mock.patch.dict(os.environ, {"MEDIA_STUDIO_KANALLAR": str(kanallar)}):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rc = cli_main(args)
    return rc, err.getvalue()


class ChannelsOutsideRepoTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.root = copy_clean_repo(self.tmp / "repo", with_groups=False)
        self.kanallar = self.tmp / "disarida"

    def test_valid_without_groups(self) -> None:
        res = validate_repo(self.root)
        self.assertTrue(res.ok, msg=f"Hatalar: {res.errors}")

    def test_new_group_without_groups_gives_hint(self) -> None:
        rc, err = _run(["--root", str(self.root), "new-group", "yeni", "--name", "Yeni"], self.kanallar)
        self.assertNotEqual(rc, 0)
        self.assertIn("studio.py setup", err)
        self.assertFalse((self.root / "groups").exists())

    def test_cli_links_channels_and_writes_through_link(self) -> None:
        self.kanallar.mkdir()
        rc, err = _run(["--root", str(self.root), "new-group", "yeni", "--name", "Yeni"], self.kanallar)
        self.assertEqual(rc, 0, msg=err)
        self.assertTrue((self.root / "groups").is_symlink())
        self.assertTrue((self.kanallar / "yeni" / "GROUP.yaml").is_file())

    def test_setup_creates_folder_and_link(self) -> None:
        target = self.tmp / "drive" / "kanallar"
        rc, err = _run(["--root", str(self.root), "setup", "--kanallar", str(target)], self.kanallar)
        self.assertEqual(rc, 0, msg=err)
        self.assertTrue(target.is_dir())
        self.assertEqual((self.root / "groups").resolve(), target.resolve())
        rc, err = _run(["--root", str(self.root), "setup", "--kanallar", str(target)], self.kanallar)
        self.assertEqual(rc, 0, msg=err)  # ikinci calistirma zararsiz
        rc, err = _run(["--root", str(self.root), "setup", "--kanallar", str(self.tmp / "baska")], self.kanallar)
        self.assertNotEqual(rc, 0)  # var olan linki sessizce degistirmez

    def test_validate_does_not_create_link(self) -> None:
        self.kanallar.mkdir()
        rc, err = _run(["--root", str(self.root), "validate"], self.kanallar)
        self.assertEqual(rc, 0, msg=err)
        self.assertFalse((self.root / "groups").is_symlink())

    def test_secret_scan_covers_linked_channels(self) -> None:
        self.kanallar.mkdir()
        (self.root / "groups").symlink_to(self.kanallar)
        (self.kanallar / ".env").write_text("KEY=1\n", encoding="utf-8")
        res = validate_repo(self.root)
        self.assertTrue(any("groups/.env" in e for e in res.errors), msg=f"Hatalar: {res.errors}")


if __name__ == "__main__":
    unittest.main()
