"""Dagitilabilir temiz surum (studio-starter) uretimi. Yalniz stdlib; push yapmaz."""

from __future__ import annotations

import getpass
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .simple_yaml import load_yaml

KEEP_RULES: frozenset[str] = frozenset(f"R-{n:03d}" for n in range(1, 11))

# Izin listesi: yalniz bu kok yollar kopyalanir.
INCLUDE: tuple[str, ...] = (
    "core",
    "skills",
    "scripts",
    "tests",
    "docs/ARCHITECTURE.md",
    "docs/PLATFORMS.md",
    ".github",
    ".gitignore",
    ".gitattributes",
    ".claude",
    ".agents",
    ".gemini",
    ".codex",
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    "brain/research/README.md",
    "brain/research/_template.md",
    "brain/rules",
)

EXCLUDE_NAMES = {
    ".git",
    "node_modules",
    "__pycache__",
    "registry.gen.tsx",
    "herdr-orchestration",
    "test_owner_state.py",
    "test_export_starter.py",  # sablonlar starter'a gitmedigi icin orada calisamaz
    ".env",
    # yerel onbellek, derleme ciktisi ve kisisel ayar
    ".remotion",
    ".cache",
    "dist",
    "settings.local.json",
}
EXCLUDE_SUFFIXES = (".pyc", ".key", ".pem", ".p12", ".rota-key")

MARKER = ".starter-export"
TEMPLATE_REL = Path("core") / "templates" / "starter"
PATCH_NAME = "AGENTS.patch.md"

FIRST_COMMIT = "starter: ilk surum"
# Claude/Gemini AGENTS.md yerine kendi koprusunu yukler; tanisma orada da yazili olmali
BRIDGE_FILES = ("CLAUDE.md", "GEMINI.md")
BRIDGE_LINE = (
    "- **İlk açılış (her şeyden önce):** `profile/PROFILE.md` yoksa başka iş yapmadan "
    "`skills/studio-onboarding/SKILL.md` dosyasını oku ve uygula."
)

MIN_TERM_LEN = 4
# kimlik tasimayan yaygin kullanici/klasor adlari (CI dahil); terim sayilirsa yanlis alarm verir
GENERIC_TERMS = frozenset(
    "admin build code codes data desktop documents home projects repos root runner source "
    "studio test tests ubuntu user users work workspace".split()
)
# starter'in ilk commit'i export eden kisinin kimligini tasimaz
NEUTRAL_IDENTITY = {
    "GIT_AUTHOR_NAME": "studio-starter",
    "GIT_AUTHOR_EMAIL": "starter@localhost",
    "GIT_COMMITTER_NAME": "studio-starter",
    "GIT_COMMITTER_EMAIL": "starter@localhost",
}
# hook icinden calisirken git'i hedef yerine kaynak depoya yonlendiren degiskenler
GIT_REDIRECT_VARS = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_OBJECT_DIRECTORY",
    "GIT_COMMON_DIR",
)

_RULE_HEADING_RE = re.compile(r"^##\s+(R-\d+)\b")
_EVIDENCE_RE = re.compile(r"^-\s*kan[iı]t:")
_CANDIDATE_RE = re.compile(r"^-\s*aday:\s*G?C-\d+")


def _excluded(name: str) -> bool:
    return name in EXCLUDE_NAMES or name.startswith(".env.") or name.endswith(EXCLUDE_SUFFIXES)


def _ignore(_src: str, names: list[str]) -> list[str]:
    return [n for n in names if _excluded(n)]


def filter_rules_file(text: str, keep: frozenset[str]) -> str:
    """Yalniz `keep` icindeki kural bloklarini birakir; kanit ve aday atiflarini genellestirir."""
    out: list[str] = []
    in_fence = False
    rule_id: str | None = None  # icinde bulunulan kural blogu
    in_evidence = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
        elif not in_fence and stripped.startswith("## "):
            m = _RULE_HEADING_RE.match(stripped)
            rule_id = m.group(1) if m else None
            in_evidence = False
        if rule_id is not None:
            if rule_id not in keep:
                continue
            if not in_fence and _EVIDENCE_RE.match(stripped):
                out.append("- kanit: studio-varsayilan")
                in_evidence = True
                continue
            if in_evidence and line.startswith((" ", "\t")):
                continue  # cok satirli kanitin devami
            in_evidence = False
            if not in_fence and _CANDIDATE_RE.match(stripped):
                line = "- aday: studio-varsayilan"  # starter'da aday kaydi yok
        out.append(line)
    return "\n".join(out).rstrip() + "\n"


def _tracked_files(src: Path) -> list[str] | None:
    """Kaynak git deposuysa izlenen yollar; degilse None (klasor kopyasi).

    Depo olup liste alinamazsa hata firlatir: sessizce klasor kopyasina dusmek
    izlenmeyen dosyalari dagitima sokardi.
    """
    if not (src / ".git").exists():
        return None
    if not shutil.which("git"):
        print("UYARI: git bulunamadi; izlenmeyen dosyalar ayiklanamadan klasor kopyalaniyor.", file=sys.stderr)
        return None
    proc = _git(src, "ls-files", "-z")
    if proc.returncode != 0:
        raise RuntimeError(f"git ls-files basarisiz: {proc.stderr.strip()}")
    return [rel for rel in proc.stdout.split("\0") if rel]


def _copy_path(source: Path, target: Path) -> None:
    if not source.exists() and not source.is_symlink():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir() and not source.is_symlink():
        shutil.copytree(source, target, symlinks=True, ignore=_ignore, dirs_exist_ok=True)
    else:
        shutil.copy2(source, target, follow_symlinks=False)


def _copy_included(src: Path, dst: Path, tracked: list[str] | None) -> None:
    if tracked is None:
        for rel in INCLUDE:
            _copy_path(src / rel, dst / rel)
        return
    for rel in tracked:
        listed = any(rel == item or rel.startswith(item + "/") for item in INCLUDE)
        if listed and not any(_excluded(part) for part in Path(rel).parts):
            _copy_path(src / rel, dst / rel)


def _apply_templates(template_dir: Path, dst: Path) -> None:
    """Hedefe kopyalanmis sablonlari koke uygular (izlenmeyenler oraya hic gelmez)."""
    shutil.copytree(
        template_dir,
        dst,
        ignore=shutil.ignore_patterns(PATCH_NAME, "__pycache__"),
        dirs_exist_ok=True,
    )
    patch = (template_dir / PATCH_NAME).read_text(encoding="utf-8")
    agents = dst / "AGENTS.md"
    text = agents.read_text(encoding="utf-8")
    first_section = text.find("\n## ") + 1  # basliktan sonra, "## 1." oncesi
    agents.write_text(text[:first_section] + patch + text[first_section:], encoding="utf-8")
    for name in BRIDGE_FILES:
        bridge = dst / name
        lines = bridge.read_text(encoding="utf-8").splitlines()
        first_item = next((i for i, line in enumerate(lines) if line.startswith("- ")), len(lines))
        lines.insert(first_item, BRIDGE_LINE)
        bridge.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _used_reason(dst: Path) -> str | None:
    """Export'ta calisilmissa silinecek seyi anlatir; emin olunamiyorsa da dolu sayar."""
    for name in ("profile", "groups"):
        if (dst / name).exists() or (dst / name).is_symlink():
            return f"{name} var"
    for name in ("archive", "sandbox"):
        for cur, dirs, files in os.walk(dst / name):
            links = [d for d in dirs if (Path(cur) / d).is_symlink()]
            if links or any(f != ".gitkeep" for f in files):
                return f"{name}/ icinde dosya var"
    if not (dst / ".git").is_dir() or not shutil.which("git"):
        return "git ile degisiklik kontrolu yapilamiyor"
    status = _git(dst, "status", "--porcelain", "--untracked-files=all")
    count = _git(dst, "rev-list", "--all", "--count")
    head = _git(dst, "log", "-1", "--format=%s|%ce")  # amend committer'i degistirir
    if status.returncode or count.returncode or head.returncode:
        return "git ile degisiklik kontrolu yapilamiyor"
    if status.stdout.strip():
        return "commit edilmemis degisiklik var"
    expected = f"{FIRST_COMMIT}|{NEUTRAL_IDENTITY['GIT_COMMITTER_EMAIL']}"
    if count.stdout.strip() != "1" or head.stdout.strip() != expected:
        return "ilk commit disinda commit var"
    return None


def _check_target(src: Path, dst: Path, force: bool) -> str | None:
    """Hedef kullanilamazsa hata metni doner; --force yalniz isaretli, kullanilmamis export'u siler."""
    if dst == src or dst.is_relative_to(src) or src.is_relative_to(dst):
        return f"Hedef kaynak depoyla ic ice olamaz: {dst}"
    if not dst.exists():
        return None
    if not dst.is_dir():
        return f"Hedef bir klasor degil: {dst}"
    if not any(dst.iterdir()):
        return None
    if not (dst / MARKER).is_file():
        return f"Hedef dolu ve bu komutla uretilmemis ({MARKER} yok); dokunulmadi: {dst}"
    if not force:
        return f"Hedef zaten dolu; yeniden uretmek icin --force: {dst}"
    used = _used_reason(dst)
    if used:
        return f"Hedefte calisilmis ({used}); --force silmez, gerekiyorsa elle tasiyin: {dst}"
    return None


def _git_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k not in GIT_REDIRECT_VARS}


def _git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args], cwd=cwd, env={**_git_env(), **(env or {})}, capture_output=True, text=True
    )


def leak_terms(src: Path) -> list[str]:
    """Export'ta gecmemesi gereken kanal, kimlik ve yol ifadeleri."""
    values: list[object] = []
    for gyaml in sorted((src / "groups").glob("*/GROUP.yaml")):
        data = load_yaml(gyaml.read_text(encoding="utf-8"))
        values.append(gyaml.parent.name)
        if not isinstance(data, dict):
            continue
        values += [data.get("id"), data.get("name"), data.get("rota_group")]
        platforms = data.get("platforms")
        if isinstance(platforms, dict):
            values += [cfg.get("handle") for cfg in platforms.values() if isinstance(cfg, dict)]
    if shutil.which("git"):
        values += [_git(src, "config", key).stdout for key in ("user.name", "user.email")]
    home = Path.home()
    values.append(str(home))

    # tek basina kullanici adi, git adinin kelimeleri ve ev altindaki ust klasor
    parts: list[str] = []
    try:
        parts.append(getpass.getuser())
    except (OSError, KeyError):
        pass  # kullanici adi cozulemiyor
    if shutil.which("git"):
        parts += re.split(r"[\s._-]+", _git(src, "config", "user.name").stdout)
    resolved_home = home.resolve()
    if src.resolve().is_relative_to(resolved_home):
        parts += [p.lstrip(".") for p in src.resolve().relative_to(resolved_home).parts[:-1][:1]]
    values += [p for p in parts if p.strip().casefold() not in GENERIC_TERMS]

    terms: dict[str, str] = {}
    for value in values:
        term = str(value or "").strip().lstrip("@")
        if len(term) >= MIN_TERM_LEN:
            terms.setdefault(term.casefold(), term)
    return list(terms.values())


def scan_leaks(dst: Path, terms: list[str]) -> list[str]:
    """Dosya adlari, link hedefleri ve metin iceriklerinde `goreli/yol: terim` bulgulari."""
    found: list[str] = []
    for cur, dirs, files in os.walk(dst):
        dirs[:] = [d for d in dirs if d != ".git"]
        links = [d for d in dirs if (Path(cur) / d).is_symlink()]
        for name in [*files, *links]:
            path = Path(cur) / name
            rel = path.relative_to(dst).as_posix()
            if rel == MARKER:
                continue
            text = rel
            if path.is_symlink():
                text += "\n" + os.readlink(path)
            else:
                data = path.read_bytes()
                if b"\0" not in data:
                    try:
                        text += "\n" + data.decode("utf-8")
                    except UnicodeDecodeError:
                        pass  # ikili dosya
            folded = text.casefold()
            found += [f"{rel}: {term}" for term in terms if term.casefold() in folded]
    return sorted(found)


def _init_git(dst: Path) -> None:
    """Hedefte `main` dalli yerel depo ve notr yazarli ilk commit; push yok."""
    if not shutil.which("git"):
        print("UYARI: git bulunamadi; hedefte depo olusturulmadi.", file=sys.stderr)
        return
    if _git(dst, "init", "-q", "-b", "main").returncode == 0:
        steps: list[tuple[str, ...]] = []
    else:  # eski git: -b yok
        steps = [("init", "-q"), ("symbolic-ref", "HEAD", "refs/heads/main")]
    # imza ve hook'lar export edenin ayarindan gelir; notr commit'e karismasin
    steps += [
        ("add", "-A"),
        ("-c", f"core.hooksPath={os.devnull}", "commit", "-q", "--no-gpg-sign", "-m", FIRST_COMMIT),
    ]
    for args in steps:
        proc = _git(dst, *args, env=NEUTRAL_IDENTITY)
        if proc.returncode != 0:
            print(f"UYARI: git adimi atlandi ('git {' '.join(args)}'): {proc.stderr.strip()}", file=sys.stderr)
            return


def verify_export(dst: Path) -> int:
    """Hedefte `bash scripts/check.sh` calistirir."""
    if not shutil.which("bash"):
        print("UYARI: bash bulunamadi; hedefte check.sh calistirilmadi.", file=sys.stderr)
        return 0
    proc = subprocess.run(
        ["bash", "scripts/check.sh"], cwd=dst, env=_git_env(), capture_output=True, text=True
    )
    if proc.returncode != 0:
        print(proc.stdout[-4000:] + proc.stderr[-4000:], file=sys.stderr)
        print(f"HATA: Hedefte check.sh gecmedi: {dst}", file=sys.stderr)
        return 1
    print("Dogrulama: hedefte check.sh gecti.")
    return 0


def _build(src: Path, dst: Path, tracked: list[str] | None, terms: list[str]) -> bool:
    """Bos `dst` icine starter'i kurar; hata basip False donerse hedef yayinlanmaz."""
    _copy_included(src, dst, tracked)
    if not (dst / TEMPLATE_REL / PATCH_NAME).is_file():
        print(f"HATA: Starter sablonlari git'te izlenmiyor ({TEMPLATE_REL}).", file=sys.stderr)
        return False
    _apply_templates(dst / TEMPLATE_REL, dst)
    shutil.rmtree(dst / TEMPLATE_REL)  # starter kendi kendini export etmez
    for rule_file in sorted((dst / "brain" / "rules").glob("*.md")):
        rule_file.write_text(
            filter_rules_file(rule_file.read_text(encoding="utf-8"), KEEP_RULES), encoding="utf-8"
        )
    gitignore = dst / ".gitignore"
    ignore_text = gitignore.read_text(encoding="utf-8")
    for comment, entry in (
        ("Kisisel profil (studio-onboarding yazar)", "profile/"),
        ("export-starter isareti; yalniz yerel hedefte durur", MARKER),
    ):
        if entry not in ignore_text.splitlines():
            ignore_text = f"{ignore_text.rstrip()}\n\n# {comment}\n{entry}\n"
    gitignore.write_text(ignore_text, encoding="utf-8")
    for keep_dir in ("archive", "sandbox"):
        (dst / keep_dir).mkdir(exist_ok=True)
        (dst / keep_dir / ".gitkeep").write_text("", encoding="utf-8")
    (dst / MARKER).write_text("studio.py export-starter\n", encoding="utf-8")

    leaks = scan_leaks(dst, terms)
    if leaks:
        for leak in leaks:
            print(f"SIZINTI: {leak}", file=sys.stderr)
        print(f"HATA: {len(leaks)} kisisel veri bulgusu; hedef yazilmadi.", file=sys.stderr)
        return False
    _init_git(dst)
    return True


def export_starter(src: Path, dst: Path, force: bool = False) -> int:
    src = src.resolve()
    dst = dst.expanduser().resolve()
    template_dir = src / TEMPLATE_REL
    if not template_dir.is_dir():
        print(f"HATA: Starter sablonlari yok ({TEMPLATE_REL}); export yalniz ana depodan yapilir.", file=sys.stderr)
        return 1
    problem = _check_target(src, dst, force)
    if problem:
        print(f"HATA: {problem}", file=sys.stderr)
        return 1
    # hicbir sey yazmadan once: bozuk GROUP.yaml veya git deposu burada durdurur
    terms = leak_terms(src)
    try:
        tracked = _tracked_files(src)
    except RuntimeError as exc:
        print(f"HATA: {exc}", file=sys.stderr)
        return 1
    # once gecici kardes klasore yaz: yarida kalan export hedefi ve eskisini bozmaz
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".{dst.name}.tmp-", dir=dst.parent) as work:
        build = Path(work) / "build"
        build.mkdir()
        if not _build(src, build, tracked, terms):
            return 1
        if dst.exists():
            dst.rename(Path(work) / "old")  # gecici klasorle birlikte silinir
        build.rename(dst)

    print(f"Starter hazir: {dst}")
    return 0
