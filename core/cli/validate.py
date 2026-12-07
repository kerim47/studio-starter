"""Anti-drift repository validator for media-studio."""

from __future__ import annotations

import itertools
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .brain import (
    FORBIDDEN_MODEL_RE,
    FORBIDDEN_PATHS_RE,
    ISO_DATE_RE,
    RECORD_HEADING_RE,
    REQUIRED_BRAIN_FILES,
    SECRET_PATTERNS as BRAIN_SECRET_PATTERNS,
    VALID_APPROVED_STATUSES,
    VALID_CANDIDATE_STATUSES,
    VALID_REJECTED_STATUSES,
    _strip_quotes,
    list_active_group_slugs,
    parse_memory_file,
    scan_sensitive_text,
)
from .simple_yaml import load_yaml, parse_frontmatter

ALLOWED_ROOT_ENTRIES = {
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    "STATE.md",
    "README.md",
    ".gitignore",
    ".gitattributes",
    ".git",
    ".github",
    ".claude",
    ".agents",
    ".gemini",
    ".codex",
    "docs",
    "brain",
    "skills",
    "core",
    "groups",
    "sandbox",
    "archive",
    "scripts",
    "tests",
    "profile",
    ".starter-export",
}

REQUIRED_ROOT_FILES = (
    "AGENTS.md",
    "CLAUDE.md",
    "GEMINI.md",
    "STATE.md",
    "README.md",
    ".gitignore",
)

BRIDGE_FILES = ("CLAUDE.md", "GEMINI.md")
BRIDGE_MAX_LINES = 30
STATE_WARN_LINES = 60
STATE_MAX_LINES = 80
SKILL_MAX_LINES = 250

SKILL_SYMLINKS = (
    ".claude/skills",
    ".agents/skills",
    ".gemini/skills",
    ".codex/skills",
)

ALLOWED_GROUP_PLATFORMS = {"youtube", "instagram", "tiktok"}
ALLOWED_ROTA_PLATFORMS = {"youtube", "instagram", "tiktok", "facebook"}
ALLOWED_ENGINES = {
    "remotion-threejs",
    "remotion-2d",
    "hyperframes",
    "ai-video",
    "hybrid",
    "ffmpeg-cut",
}
AUDIENCE_STR_FIELDS = ("locale", "addressing", "tone", "humor_level", "narrative_style")
VALID_RESEARCH_VERIFICATIONS = {"verified", "partial", "draft"}
VALID_EPISODE_STATUSES = {
    "idea",
    "brief",
    "script",
    "audio",
    "scene",
    "render",
    "qa",
    "ready",
    "scheduled",
    "published",
    "archived",
}

KEBAB_CASE_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
EPISODE_DIR_RE = re.compile(r"^\d{3}-[a-z0-9]+(?:-[a-z0-9]+)*$")
ISO_DATE_OR_DT_RE = ISO_DATE_RE

RULE_HEADING_RE = RECORD_HEADING_RE

FORBIDDEN_FILENAMES_RE = re.compile(r"(?:Ogrenci|Transkript|Kimlik|Pasaport)", re.IGNORECASE)
SECRET_PATTERNS = BRAIN_SECRET_PATTERNS


@dataclass
class ValidationResult:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _strip_code_fences(text: str) -> list[str]:
    kept: list[str] = []
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            kept.append(line)
    return kept


def _check_root_and_bridges(root: Path, res: ValidationResult) -> None:
    for entry in root.iterdir():
        if entry.name not in ALLOWED_ROOT_ENTRIES:
            res.errors.append(f"Kok dizinde izinsiz oge: {entry.name}")

    for req in REQUIRED_ROOT_FILES:
        if not (root / req).is_file():
            res.errors.append(f"Zorunlu kok dosya eksik: {req}")

    for bridge in BRIDGE_FILES:
        path = root / bridge
        if not path.is_file():
            continue
        text = _read_text(path)
        line_count = len(text.splitlines())
        if line_count > BRIDGE_MAX_LINES:
            res.errors.append(
                f"{bridge} cok uzun ({line_count} satir; limit {BRIDGE_MAX_LINES})"
            )
        if "AGENTS.md" not in text or "STATE.md" not in text:
            res.errors.append(f"{bridge} icinde AGENTS.md ve STATE.md atfi zorunludur")

    state_path = root / "STATE.md"
    if state_path.is_file():
        lines = len(_read_text(state_path).splitlines())
        if lines > STATE_MAX_LINES:
            res.errors.append(
                f"STATE.md satir sinirini asti ({lines} > {STATE_MAX_LINES}); archive-state calistir"
            )
        elif lines > STATE_WARN_LINES:
            res.warnings.append(f"STATE.md buyuyor ({lines}/{STATE_MAX_LINES} satir)")


def _check_vendor_neutrality(root: Path, res: ValidationResult) -> None:
    targets: list[Path] = []
    if (root / "AGENTS.md").is_file():
        targets.append(root / "AGENTS.md")
    if (root / "docs").is_dir():
        targets.extend(sorted((root / "docs").rglob("*.md")))
    if (root / "skills").is_dir():
        targets.extend(sorted((root / "skills").glob("*/SKILL.md")))
    if (root / "brain" / "research").is_dir():
        targets.extend(sorted((root / "brain" / "research").glob("*.md")))
    if (root / "brain").is_dir():
        targets.extend(sorted((root / "brain").glob("*.md")))
    if (root / "brain" / "rules").is_dir():
        targets.extend(sorted((root / "brain" / "rules").glob("*.md")))
    if (root / "groups").is_dir():
        targets.extend(sorted((root / "groups").glob("*/BRAIN.md")))

    for path in targets:
        rel = path.relative_to(root)
        text = _read_text(path)
        if FORBIDDEN_PATHS_RE.search(text):
            res.errors.append(f"Kisisel mutlak yol yasagi ihlali: {rel}")
        if FORBIDDEN_MODEL_RE.search(text):
            res.errors.append(
                f"Model bagimsizligi ihlali (uretici model adi yasak): {rel}"
            )


def _check_skills(root: Path, res: ValidationResult) -> None:
    skills_dir = root / "skills"
    if not skills_dir.is_dir():
        res.errors.append("skills/ dizini eksik")
        return

    resolved_skills = skills_dir.resolve()
    for link_rel in SKILL_SYMLINKS:
        link_path = root / link_rel
        if not link_path.is_symlink():
            res.errors.append(f"Skill symlink eksik: {link_rel} -> ../skills")
            continue
        if link_path.resolve() != resolved_skills:
            res.errors.append(
                f"Skill symlink yanlis hedefe bakiyor: {link_rel} -> {os.readlink(link_path)}"
            )

    skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir())
    if not skill_dirs:
        res.errors.append("skills/ altinda hic skill tanimli degil")
        return

    for sdir in skill_dirs:
        if not KEBAB_CASE_RE.match(sdir.name):
            res.errors.append(f"Skill klasor adi kebab-case olmali: skills/{sdir.name}")
        skill_md = sdir / "SKILL.md"
        if not skill_md.is_file():
            res.errors.append(f"Eksik dosya: skills/{sdir.name}/SKILL.md")
            continue
        text = _read_text(skill_md)
        lines = text.splitlines()
        if len(lines) > SKILL_MAX_LINES:
            res.errors.append(
                f"skills/{sdir.name}/SKILL.md cok uzun ({len(lines)} > {SKILL_MAX_LINES})"
            )
        fm, body = parse_frontmatter(text)
        if not fm:
            res.errors.append(f"skills/{sdir.name}/SKILL.md YAML frontmatter eksik")
            continue
        if fm.get("name") != sdir.name:
            res.errors.append(
                f"skills/{sdir.name}/SKILL.md frontmatter 'name' klasorle eslesmiyor: {fm.get('name')!r}"
            )
        desc = fm.get("description")
        if not isinstance(desc, str) or not desc.strip():
            res.errors.append(f"skills/{sdir.name}/SKILL.md frontmatter 'description' bos")
        if "## Kapı Ölçütü" not in body and "## Kapi Olcutu" not in body:
            res.errors.append(f"skills/{sdir.name}/SKILL.md icinde '## Kapı Ölçütü' eksik")


def _validate_memory_record_schema(
    rec: Any,
    expected_kind: str,
    res: ValidationResult,
    active_slugs: list[str],
) -> None:
    """Validate status, required metadata fields, and sensitive/leak constraints for one record."""
    loc = f"{rec.rel_path} ({rec.record_id})"
    status = rec.status
    fields = rec.fields

    if expected_kind == "approved":
        if status:
            if status not in VALID_APPROVED_STATUSES:
                res.errors.append(
                    f"{loc} gecersiz onayli durum ({status!r}); izinli: {sorted(VALID_APPROVED_STATUSES)}"
                )
        else:
            res.warnings.append(f"{loc} eski sema: 'durum' alani henuz eklenmemis")

        body_text = rec.text
        if not body_text:
            body_key = "'karar'" if rec.prefix == "D" else "'kural'"
            res.errors.append(f"{loc} zorunlu {body_key} alani bos")

        if not rec.evidence:
            res.errors.append(f"{loc} zorunlu 'kanit' alani bos")

        onay = _strip_quotes(fields.get("onay", "")).strip()
        if not onay or not ISO_DATE_RE.match(onay):
            res.errors.append(f"{loc} zorunlu 'onay' alani ISO tarih (YYYY-MM-DD) olmali: {onay!r}")

        if status in ("superseded", "moved"):
            replaced_by = _strip_quotes(fields.get("yerine_gecen", "")).strip()
            if not replaced_by:
                res.errors.append(f"{loc} durum={status!r} iken 'yerine_gecen' zorunludur")

    elif expected_kind == "pending":
        if status and status not in VALID_CANDIDATE_STATUSES:
            res.errors.append(
                f"{loc} aday kaydinda gecersiz durum ({status!r}); izinli: {sorted(VALID_CANDIDATE_STATUSES)}"
            )
        if not rec.text:
            res.errors.append(f"{loc} aday metni ('oneri'/'kural') bos")
        if not rec.evidence:
            res.errors.append(f"{loc} zorunlu 'kanit' alani bos")
        tarih = _strip_quotes(fields.get("tarih", "")).strip()
        if not tarih or not ISO_DATE_RE.match(tarih):
            res.errors.append(f"{loc} zorunlu 'tarih' alani ISO tarih (YYYY-MM-DD) olmali: {tarih!r}")
        if status == "approved":
            replaced_by = _strip_quotes(fields.get("yerine_gecen", "")).strip()
            if not replaced_by:
                res.errors.append(f"{loc} durum='approved' iken 'yerine_gecen' zorunludur")

    elif expected_kind == "rejected":
        if status and status not in VALID_REJECTED_STATUSES:
            res.errors.append(f"{loc} reddedilen kayitta durum 'rejected' olmali (bulunan: {status!r})")
        if not rec.text:
            res.errors.append(f"{loc} reddedilen oneri metni ('oneri'/'kural') bos")
        ret_date = _strip_quotes(fields.get("ret_tarihi", "") or fields.get("tarih", "")).strip()
        if not ret_date or not ISO_DATE_RE.match(ret_date):
            res.errors.append(f"{loc} reddedilen kayitta 'ret_tarihi' (veya 'tarih') ISO tarih olmali")
        ret_reason = _strip_quotes(fields.get("ret_gerekcesi", "") or fields.get("gerekce", "")).strip()
        if not ret_reason:
            res.errors.append(f"{loc} reddedilen kayitta 'ret_gerekcesi' zorunludur")

    for fkey, fval in fields.items():
        is_ev = fkey == "kanit"
        for issue in scan_sensitive_text(
            fval, is_evidence=is_ev, active_groups=active_slugs, scope=rec.scope
        ):
            res.errors.append(f"{loc} alan '{fkey}' ihlali: {issue}")


def _check_brain(root: Path, res: ValidationResult) -> None:
    brain_dir = root / "brain"
    for rel in REQUIRED_BRAIN_FILES:
        if not (brain_dir / rel).is_file():
            res.errors.append(f"brain/ zorunlu dosyasi eksik: brain/{rel}")

    active_slugs = list_active_group_slugs(root)
    seen_rules: dict[str, Path] = {}
    seen_prefs: dict[str, Path] = {}
    seen_decisions: dict[str, Path] = {}
    seen_cands: dict[str, Path] = {}

    def scan_global_file(
        path: Path,
        prefix: str,
        bucket: dict[str, Path],
        expected_kind: str,
    ) -> None:
        if not path.is_file():
            return
        parsed = parse_memory_file(path, root, scope="global")
        for rec in parsed.records:
            if rec.prefix != prefix:
                res.errors.append(f"Yanlis kimlik oneki ({rec.record_id}) dosyada: {rec.rel_path}")
                continue
            if rec.record_id in bucket:
                res.errors.append(
                    f"Mukerrer kimlik {rec.record_id}: {bucket[rec.record_id].relative_to(root)} ve {rec.rel_path}"
                )
            else:
                bucket[rec.record_id] = path
            _validate_memory_record_schema(rec, expected_kind, res, active_slugs)

        for line_no, _sec, line_text in parsed.free_lines:
            for issue in scan_sensitive_text(
                line_text, is_evidence=False, active_groups=active_slugs, scope="global"
            ):
                res.errors.append(f"{parsed.rel_path}:{line_no} serbest metin ihlali: {issue}")

    rules_dir = brain_dir / "rules"
    if rules_dir.is_dir():
        for rule_file in sorted(rules_dir.glob("*.md")):
            scan_global_file(rule_file, "R", seen_rules, "approved")
    scan_global_file(brain_dir / "preferences.md", "P", seen_prefs, "approved")
    scan_global_file(brain_dir / "decisions.md", "D", seen_decisions, "approved")
    scan_global_file(brain_dir / "candidates.md", "C", seen_cands, "pending")
    scan_global_file(brain_dir / "rejected.md", "C", seen_cands, "rejected")

    res_dir = brain_dir / "research"
    if not res_dir.is_dir():
        res.errors.append("brain/research/ ortak arastirma havuzu dizini eksik")
        return
    for req_res in ("README.md", "_template.md"):
        if not (res_dir / req_res).is_file():
            res.errors.append(f"brain/research/ zorunlu dosyasi eksik: brain/research/{req_res}")

    placeholder_src_re = re.compile(r"(?:eklenecek|\btodo\b|\btbd\b|\[v\])", re.IGNORECASE)

    for rpath in sorted(res_dir.glob("*.md")):
        if rpath.name in ("README.md", "_template.md"):
            continue
        raw_text = _read_text(rpath)
        fm, body = parse_frontmatter(raw_text)
        rel = rpath.relative_to(root)
        for slug in active_slugs:
            if f"groups/{slug}/" in raw_text:
                res.errors.append(
                    f"Ortak arastirma izolasyonu ihlali ({rel}): aktif grup yolu 'groups/{slug}/' iceremez"
                )
        if not fm:
            res.errors.append(f"{rel} YAML frontmatter eksik")
            continue
        topic = fm.get("topic")
        if not isinstance(topic, str) or not topic.strip():
            res.errors.append(f"{rel} 'topic' alani zorunlu")
        rdate = fm.get("date")
        if not isinstance(rdate, str) or not ISO_DATE_OR_DT_RE.match(rdate):
            res.errors.append(f"{rel} 'date' ISO tarih olmali (YYYY-MM-DD): {rdate!r}")
        ver = fm.get("verification")
        if ver not in VALID_RESEARCH_VERIFICATIONS:
            res.errors.append(
                f"{rel} 'verification' gecersiz ({ver!r}); izinli: {sorted(VALID_RESEARCH_VERIFICATIONS)}"
            )
        sources = fm.get("sources")
        if not isinstance(sources, list) or not sources:
            res.errors.append(f"{rel} 'sources' bos olmayan liste olmali")
            sources = []

        if ver == "verified":
            for src in sources:
                s_str = str(src).strip()
                if not s_str or placeholder_src_re.search(s_str):
                    res.errors.append(
                        f"{rel} 'verified' kayit yer tutucu veya bos kaynak iceremez: {s_str!r}"
                    )
                elif not ("http://" in s_str or "https://" in s_str or "[D:" in s_str):
                    res.errors.append(
                        f"{rel} 'verified' kaynak URL veya '[D: ...]' kimligi tasimali: {s_str!r}"
                    )
            v_at = fm.get("verified_at")
            if not isinstance(v_at, str) or not ISO_DATE_OR_DT_RE.match(v_at):
                res.errors.append(f"{rel} 'verified' kayitta 'verified_at' ISO tarih olmali")
            v_by = fm.get("verified_by")
            if not isinstance(v_by, str) or not v_by.strip():
                res.errors.append(f"{rel} 'verified' kayitta 'verified_by' zorunludur")
            if "[D:" not in body:
                res.errors.append(
                    f"{rel} 'verified' kayit govdesinde en az bir '[D: ...]' olgusu bulunmalidir"
                )


def _check_rota_doc(path: Path, res: ValidationResult) -> None:
    rel = path.relative_to(path.parents[4]) if len(path.parents) >= 5 else path.name
    try:
        doc = load_yaml(_read_text(path))
    except Exception as exc:
        res.errors.append(f"Gecersiz YAML ({rel}): {exc}")
        return
    if not isinstance(doc, dict):
        res.errors.append(f"{rel} nesne olmali")
        return
    if doc.get("schema") != "rota.post/v1":
        res.errors.append(f"{rel} 'schema' degeri 'rota.post/v1' olmali (bulunan: {doc.get('schema')!r})")
    for req in ("group", "title"):
        val = doc.get(req)
        if not isinstance(val, str) or not val.strip():
            res.errors.append(f"{rel} zorunlu alani bos: {req}")
    pa = doc.get("publish_at")
    if not isinstance(pa, str) or (pa != "draft" and not ISO_DATE_OR_DT_RE.match(pa)):
        res.errors.append(f"{rel} 'publish_at' 'draft' veya ISO-8601 tarih olmali: {pa!r}")
    plats = doc.get("platforms")
    if plats is not None:
        if not isinstance(plats, dict):
            res.errors.append(f"{rel} 'platforms' bir sozluk olmali")
        else:
            extra = set(plats.keys()) - ALLOWED_ROTA_PLATFORMS
            if extra:
                res.errors.append(f"{rel} gecersiz platform anahtari: {sorted(extra)}")


def _check_episode(ep_dir: Path, group_id: str, root: Path, res: ValidationResult) -> None:
    rel = ep_dir.relative_to(root)
    if not EPISODE_DIR_RE.match(ep_dir.name):
        res.errors.append(f"Bolum klasor adi NNN-kebab-case olmali: {rel}")

    meta_path = ep_dir / "meta.yaml"
    if not meta_path.is_file():
        res.errors.append(f"Eksik bolum meta dosyasi: {rel}/meta.yaml")
    else:
        try:
            meta = load_yaml(_read_text(meta_path))
        except Exception as exc:
            res.errors.append(f"Gecersiz YAML ({rel}/meta.yaml): {exc}")
            meta = None
        if isinstance(meta, dict):
            for req in ("id", "group", "title", "status", "created"):
                val = meta.get(req)
                if not isinstance(val, str) or not val.strip():
                    res.errors.append(f"{rel}/meta.yaml zorunlu alani eksik/bos: {req}")
            if meta.get("group") and meta.get("group") != group_id:
                res.errors.append(
                    f"{rel}/meta.yaml 'group' ({meta.get('group')}) grup klasoruyle ({group_id}) uyusmuyor"
                )
            status = meta.get("status")
            if status not in VALID_EPISODE_STATUSES:
                res.errors.append(f"{rel}/meta.yaml gecersiz status: {status!r}")
        elif meta is not None:
            res.errors.append(f"{rel}/meta.yaml nesne olmali")

    rota_yaml = ep_dir / "publish" / "rota.yaml"
    if rota_yaml.is_file():
        _check_rota_doc(rota_yaml, res)


def _check_groups(root: Path, res: ValidationResult) -> None:
    tpl_dir = root / "core" / "templates" / "group"
    for req in ("GROUP.yaml", "BRAND.md", "BRAIN.md", "CALENDAR.md", "brand", "episodes"):
        if not (tpl_dir / req).exists():
            res.errors.append(f"core/templates/group eksigi: {req}")

    groups_dir = root / "groups"
    if not groups_dir.is_dir():
        return  # kanallar depo disinda; temiz klonda/CI'da kanal yoktur

    active_dirs = sorted(p for p in groups_dir.iterdir() if p.is_dir() and p.name != "_template" and not p.name.startswith("."))
    active_slugs = [p.name for p in active_dirs]

    for gdir in active_dirs:
        if not KEBAB_CASE_RE.match(gdir.name):
            res.errors.append(f"Grup klasor adi kebab-case olmali: groups/{gdir.name}")

        for req_file in ("GROUP.yaml", "BRAND.md", "BRAIN.md", "CALENDAR.md"):
            if not (gdir / req_file).is_file():
                res.errors.append(f"Eksik grup dosyasi: groups/{gdir.name}/{req_file}")
        for req_dir in ("brand", "episodes"):
            if not (gdir / req_dir).is_dir():
                res.errors.append(f"Eksik grup klasoru: groups/{gdir.name}/{req_dir}")

        other_slugs = [s for s in active_slugs if s != gdir.name]
        for root_walk, dirs, files in os.walk(gdir, followlinks=False):
            if "node_modules" in dirs:
                res.errors.append(f"groups/ altinda node_modules yasak: {Path(root_walk).relative_to(root)}")
                dirs.remove("node_modules")
            if "package.json" in files:
                res.errors.append(
                    f"groups/ altinda package.json yasak (ortak motor core/ altindadir): {Path(root_walk).relative_to(root)}/package.json"
                )
            for fname in files:
                fpath = Path(root_walk) / fname
                if fpath.is_symlink() or fpath.suffix.lower() not in {".yaml", ".yml", ".ts", ".tsx", ".py", ".md"}:
                    continue
                try:
                    ftext = fpath.read_text(encoding="utf-8")
                except (UnicodeDecodeError, OSError):
                    continue
                for other in other_slugs:
                    if f"groups/{other}/" in ftext or f"../{other}/" in ftext:
                        res.errors.append(
                            f"Capraz kanal izolasyonu ihlali: {fpath.relative_to(root)} baska gruba ({other}) referans veriyor"
                        )

        gyaml = gdir / "GROUP.yaml"
        if gyaml.is_file():
            try:
                gdata = load_yaml(_read_text(gyaml))
            except Exception as exc:
                res.errors.append(f"Gecersiz YAML (groups/{gdir.name}/GROUP.yaml): {exc}")
                gdata = None
            if isinstance(gdata, dict):
                for req in ("id", "name", "rota_group", "language", "engine", "platforms"):
                    if req not in gdata or gdata[req] in (None, ""):
                        res.errors.append(f"groups/{gdir.name}/GROUP.yaml zorunlu alani eksik: {req}")
                if gdata.get("id") != gdir.name:
                    res.errors.append(
                        f"groups/{gdir.name}/GROUP.yaml 'id' ({gdata.get('id')!r}) klasor adiyla eslesmiyor"
                    )
                engine = gdata.get("engine")
                if engine not in ALLOWED_ENGINES:
                    res.errors.append(
                        f"groups/{gdir.name}/GROUP.yaml gecersiz engine ({engine!r}); izinli: {sorted(ALLOWED_ENGINES)}"
                    )
                engine_tool = gdata.get("engine_tool")
                if engine_tool is not None and not isinstance(engine_tool, str):
                    res.errors.append(f"groups/{gdir.name}/GROUP.yaml 'engine_tool' metin olmali")
                audience = gdata.get("audience")
                if audience is not None:
                    if not isinstance(audience, dict):
                        res.errors.append(f"groups/{gdir.name}/GROUP.yaml 'audience' sozluk olmali")
                    else:
                        for afield in AUDIENCE_STR_FIELDS:
                            if afield in audience and not isinstance(audience[afield], str):
                                res.errors.append(
                                    f"groups/{gdir.name}/GROUP.yaml audience.{afield} metin olmali"
                                )
                for dict_field in ("style", "rights"):
                    if dict_field in gdata and not isinstance(gdata[dict_field], dict):
                        res.errors.append(f"groups/{gdir.name}/GROUP.yaml '{dict_field}' sozluk olmali")
                if "formats" in gdata and not isinstance(gdata["formats"], list):
                    res.errors.append(f"groups/{gdir.name}/GROUP.yaml 'formats' liste olmali")
                if "flexible_duration" in gdata and not isinstance(gdata["flexible_duration"], bool):
                    res.errors.append(f"groups/{gdir.name}/GROUP.yaml 'flexible_duration' boolean olmali")
                plats = gdata.get("platforms")
                if not isinstance(plats, dict) or not plats:
                    res.errors.append(f"groups/{gdir.name}/GROUP.yaml 'platforms' sozluk olmali")
                else:
                    extra = set(plats.keys()) - ALLOWED_GROUP_PLATFORMS
                    if extra:
                        res.errors.append(
                            f"groups/{gdir.name}/GROUP.yaml gecersiz platform: {sorted(extra)}"
                        )
                    for pname, pcfg in plats.items():
                        if not isinstance(pcfg, dict) or not isinstance(pcfg.get("enabled"), bool):
                            res.errors.append(
                                f"groups/{gdir.name}/GROUP.yaml platforms.{pname}.enabled boolean olmali"
                            )

        brain_md = gdir / "BRAIN.md"
        if brain_md.is_file():
            parsed_brain = parse_memory_file(brain_md, root, scope=f"group:{gdir.name}")
            seen_g: set[str] = set()
            seen_gc: set[str] = set()
            for rec in parsed_brain.records:
                if rec.prefix == "G":
                    if rec.section in ("pending", "rejected"):
                        res.errors.append(
                            f"{rec.rel_path} ({rec.record_id}) onayli 'G-' kaydi bekleyen/reddedilen bolumde olamaz"
                        )
                    if rec.record_id in seen_g:
                        res.errors.append(f"Mukerrer grup kimligi {rec.record_id}: {rec.rel_path}")
                    seen_g.add(rec.record_id)
                    _validate_memory_record_schema(rec, "approved", res, active_slugs)
                elif rec.prefix == "GC":
                    if rec.record_id in seen_gc:
                        res.errors.append(f"Mukerrer grup aday kimligi {rec.record_id}: {rec.rel_path}")
                    seen_gc.add(rec.record_id)
                    if rec.section == "pending":
                        _validate_memory_record_schema(rec, "pending", res, active_slugs)
                    elif rec.section == "rejected":
                        _validate_memory_record_schema(rec, "rejected", res, active_slugs)
                    else:
                        res.errors.append(
                            f"{rec.rel_path} ({rec.record_id}) 'GC-' kaydi 'Bekleyen Adaylar' veya 'Reddedilenler' bolumunde olmalidir"
                        )
                else:
                    res.errors.append(
                        f"Yanlis grup kimlik oneki ({rec.record_id}) dosyada: {rec.rel_path} (yalniz G-NNN veya GC-NNN)"
                    )

            for line_no, _sec, line_text in parsed_brain.free_lines:
                for issue in scan_sensitive_text(
                    line_text,
                    is_evidence=False,
                    active_groups=active_slugs,
                    scope=f"group:{gdir.name}",
                ):
                    res.errors.append(f"{parsed_brain.rel_path}:{line_no} ihlal: {issue}")

        ep_root = gdir / "episodes"
        if ep_root.is_dir():
            for ep_dir in sorted(p for p in ep_root.iterdir() if p.is_dir()):
                _check_episode(ep_dir, gdir.name, root, res)


def _check_privacy_and_secrets(root: Path, res: ValidationResult) -> None:
    skip_dirs = {".git", "node_modules", "__pycache__", ".venv", "venv"}
    walks = [os.walk(root, followlinks=False)]
    if (root / "groups").is_symlink():
        # os.walk linke girmez; kanal icerikleri de taranmaya devam etsin.
        walks.append(os.walk(root / "groups", followlinks=False))
    for cur_root, dirs, files in itertools.chain(*walks):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        cur_path = Path(cur_root)
        for fname in files:
            fpath = cur_path / fname
            rel = fpath.relative_to(root)
            if (
                (fname == ".env" or (fname.startswith(".env.") and fname != ".env.example"))
                or fname.endswith((".key", ".pem", ".p12", ".rota-key"))
                or FORBIDDEN_FILENAMES_RE.search(fname)
            ):
                res.errors.append(f"Gizlilik/sir dosyasi repoda bulunamaz: {rel}")
                continue

            if fpath.is_symlink():
                continue
            if fpath.suffix.lower() not in {".md", ".yaml", ".yml", ".json", ".py", ".sh", ".txt", ".ts", ".tsx"}:
                continue
            try:
                content = fpath.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for label, pat in SECRET_PATTERNS:
                if pat.search(content):
                    res.errors.append(f"Gizli anahtar/token deseni tespit edildi ({label}): {rel}")


def validate_brain_state(root: Path) -> ValidationResult:
    """Validate brain memory, group isolation, vendor neutrality, and privacy without root-entry noise."""
    root = root.resolve()
    res = ValidationResult()
    _check_vendor_neutrality(root, res)
    _check_brain(root, res)
    _check_groups(root, res)
    _check_privacy_and_secrets(root, res)
    return res


def validate_repo(root: Path) -> ValidationResult:
    """Validate structural integrity, vendor neutrality, schemas, and secrets."""
    root = root.resolve()
    res = ValidationResult()
    _check_root_and_bridges(root, res)
    _check_vendor_neutrality(root, res)
    _check_skills(root, res)
    _check_brain(root, res)
    _check_groups(root, res)
    _check_privacy_and_secrets(root, res)
    return res
