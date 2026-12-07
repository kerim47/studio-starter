"""Gecici depo kopyasi: gercek kanal klasorlerine dokunmadan sablondan ornek gruplar kurar."""

from __future__ import annotations

import contextlib
import io
import shutil
from pathlib import Path

from core.cli.studio import main as cli_main

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_GROUPS = ("kanal-a", "kanal-b", "kanal-c", "kanal-d")


def copy_clean_repo(dst: Path, with_groups: bool = True) -> Path:
    def ignore(src: str, names: list[str]) -> list[str]:
        skip = {".git", "__pycache__", ".venv", "node_modules"}
        if Path(src) == REPO_ROOT:
            skip.add("groups")  # linki kopyalamak testleri gercek kanallara yazdirabilir
        return [n for n in names if n in skip]

    shutil.copytree(REPO_ROOT, dst, symlinks=True, ignore=ignore)
    if with_groups:
        (dst / "groups").mkdir()
        with contextlib.redirect_stdout(io.StringIO()):
            for slug in FIXTURE_GROUPS:
                if cli_main(["--root", str(dst), "new-group", slug, "--name", slug]) != 0:
                    raise RuntimeError(f"fixture grubu acilamadi: {slug}")
    return dst
