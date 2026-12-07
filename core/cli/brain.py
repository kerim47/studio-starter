"""Zero-dependency persistent brain memory parser, validator helpers, and CLI."""

from __future__ import annotations

import datetime as _dt
import difflib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .simple_yaml import load_yaml

RECORD_HEADING_RE = re.compile(r"^##\s+((?:GC|R|P|D|C|G)-\d+)\b")
SECTION_HEADING_RE = re.compile(r"^##\s+(?!#)(.+)$")
ISO_DATE_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?)?$"
)

VALID_APPROVED_STATUSES = {"active", "superseded", "deprecated", "moved"}
VALID_CANDIDATE_STATUSES = {"pending", "approved"}
VALID_REJECTED_STATUSES = {"rejected"}
ALL_RECORD_STATUSES = VALID_APPROVED_STATUSES | VALID_CANDIDATE_STATUSES | VALID_REJECTED_STATUSES

REQUIRED_BRAIN_FILES = (
    "rules/workflow.md",
    "rules/story.md",
    "rules/audio.md",
    "rules/animation.md",
    "rules/qa.md",
    "rules/publish.md",
    "decisions.md",
    "preferences.md",
    "candidates.md",
    "rejected.md",
)

STAGE_TO_RULE_FILE = {
    "workflow": "workflow.md",
    "story": "story.md",
    "audio": "audio.md",
    "animation": "animation.md",
    "qa": "qa.md",
    "publish": "publish.md",
}

FORBIDDEN_PATHS_RE = re.compile(r"(?:/home/|/Users/|[A-Za-z]:\\Users\\)")
FORBIDDEN_MODEL_RE = re.compile(r"\b(?:Opus|Sonnet|Haiku|Fable)\b", re.IGNORECASE)

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("enc:" + "v1", re.compile(r"enc:" + r"v1:[A-Za-z0-9+/=_-]{16,}")),
    ("sk-" + "ant", re.compile(r"sk-" + r"ant-[A-Za-z0-9_-]{16,}")),
    ("sk-" + "proj", re.compile(r"sk-" + r"proj-[A-Za-z0-9_-]{16,}")),
    ("sk-api", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("ghp" + "_", re.compile(r"ghp" + r"_[A-Za-z0-9]{20,}")),
    ("github_pat", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("google-api", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
    ("bearer-token", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{20,}\b")),
    (
        "credential-assignment",
        re.compile(
            r"(?i)\b(?:api[_-]?key|access[_-]?token|secret[_-]?key|password|parola|sifre)\s*[:=]\s*[\"']?[^\s\"']{6,}"
        ),
    ),
)

PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("tr-iban", re.compile(r"\bTR\d{2}(?:\s?\d{4}){5}\s?\d{2}\b")),
    ("tr-phone", re.compile(r"(?:\+90|0090|\b0)\s?5\d{2}[\s-]?\d{3}[\s-]?\d{2}[\s-]?\d{2}\b")),
    ("tckn", re.compile(r"(?i)\b(?:tc|tckn|tc\s*kimlik|kimlik\s*no)\D{0,12}[1-9]\d{10}\b")),
)

_TR_TRANSLIT = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def normalize_key(raw: str) -> str:
    """Normalize Turkish/ASCII field names to canonical lowercase snake_case keys."""
    ascii_key = raw.strip().translate(_TR_TRANSLIT).lower()
    ascii_key = re.sub(r"[\s-]+", "_", ascii_key)
    return ascii_key.strip("_")


def normalize_section(raw: str) -> str:
    """Classify markdown section headings inside BRAIN.md files."""
    low = normalize_key(raw)
    if "bekleyen" in low and "aday" in low:
        return "pending"
    if "reddedilen" in low:
        return "rejected"
    if "aktif" in low and "kayit" in low:
        return "active"
    return "other"


def _strip_quotes(val: str) -> str:
    s = val.strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1]
    return s


def _parse_tags(raw: str) -> list[str]:
    s = raw.strip()
    if s.startswith("[") and s.endswith("]"):
        inner = s[1:-1].strip()
        if not inner:
            return []
        return [_strip_quotes(part.strip()) for part in inner.split(",") if part.strip()]
    return [_strip_quotes(part.strip()) for part in s.split(",") if part.strip()]


@dataclass
class MemoryRecord:
    record_id: str
    prefix: str
    path: Path
    rel_path: str
    scope: str
    section: str
    fields: dict[str, str] = field(default_factory=dict)
    raw_fields: dict[str, str] = field(default_factory=dict)
    start_line: int = 0
    end_line: int = 0

    @property
    def status(self) -> str:
        return _strip_quotes(self.fields.get("durum", "")).strip().lower()

    @property
    def text(self) -> str:
        for key in ("kural", "karar", "oneri"):
            if key in self.fields and self.fields[key].strip():
                return self.fields[key].strip()
        return ""

    @property
    def evidence(self) -> str:
        return self.fields.get("kanit", "").strip()

    @property
    def tags(self) -> list[str]:
        raw = self.fields.get("etiketler", "")
        return _parse_tags(raw) if raw else []


@dataclass
class ParsedMemoryFile:
    path: Path
    rel_path: str
    scope: str
    records: list[MemoryRecord] = field(default_factory=list)
    free_lines: list[tuple[int, str, str]] = field(default_factory=list)
    legacy_bullets: list[str] = field(default_factory=list)


def list_active_group_slugs(root: Path) -> list[str]:
    groups_dir = root / "groups"
    if not groups_dir.is_dir():
        return []
    return sorted(p.name for p in groups_dir.iterdir() if p.is_dir() and p.name != "_template" and not p.name.startswith("."))


def parse_memory_file(path: Path, root: Path, scope: str) -> ParsedMemoryFile:
    """Parse structured ## ID records and free-form lines outside code fences."""
    rel_path = path.relative_to(root).as_posix() if path.is_relative_to(root) else path.as_posix()
    parsed = ParsedMemoryFile(path=path, rel_path=rel_path, scope=scope)
    if not path.is_file():
        return parsed

    lines = path.read_text(encoding="utf-8").splitlines()
    in_fence = False
    current_section = "root"
    current_rec: MemoryRecord | None = None
    last_key: str | None = None

    def flush_record(end_idx: int) -> None:
        nonlocal current_rec, last_key
        if current_rec is not None:
            current_rec.end_line = end_idx
            parsed.records.append(current_rec)
            current_rec = None
            last_key = None

    field_re = re.compile(r"^-\s*([A-Za-zÇĞİÖŞÜçğıöşü0-9 _-]+):\s*(.*)$")

    for idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        m_rec = RECORD_HEADING_RE.match(stripped)
        if m_rec:
            flush_record(idx - 1)
            rec_id = m_rec.group(1)
            prefix = rec_id.split("-", 1)[0]
            current_rec = MemoryRecord(
                record_id=rec_id,
                prefix=prefix,
                path=path,
                rel_path=rel_path,
                scope=scope,
                section=current_section,
                start_line=idx,
            )
            continue

        m_sec = SECTION_HEADING_RE.match(stripped)
        if m_sec:
            flush_record(idx - 1)
            current_section = normalize_section(m_sec.group(1))
            continue

        if stripped.startswith("# "):
            flush_record(idx - 1)
            continue

        if current_rec is not None:
            m_field = field_re.match(stripped)
            if m_field:
                orig_key = m_field.group(1).strip()
                norm_key = normalize_key(orig_key)
                val = m_field.group(2).strip()
                current_rec.fields[norm_key] = val
                current_rec.raw_fields[orig_key] = val
                last_key = norm_key
            elif stripped and last_key is not None and not stripped.startswith("- "):
                prev = current_rec.fields.get(last_key, "")
                current_rec.fields[last_key] = f"{prev} {stripped}".strip()
            elif stripped:
                parsed.free_lines.append((idx, current_section, raw_line))
        else:
            if stripped:
                parsed.free_lines.append((idx, current_section, raw_line))
                if stripped.startswith("- ") and not stripped.startswith("- (Henüz") and not stripped.startswith("- (Henuz"):
                    parsed.legacy_bullets.append(stripped[2:].strip())

    flush_record(len(lines))
    return parsed


def scan_sensitive_text(
    text: str,
    *,
    is_evidence: bool = False,
    active_groups: tuple[str, ...] | list[str] = (),
    scope: str = "global",
) -> list[str]:
    """Check text for personal paths, vendor model names, secrets, PII, and group leaks."""
    issues: list[str] = []
    if not text:
        return issues

    if FORBIDDEN_PATHS_RE.search(text):
        issues.append("kisisel mutlak yol (/home/, /Users/ veya C:\\Users\\)")
    if FORBIDDEN_MODEL_RE.search(text):
        issues.append("uretici model adi (model-bagimsizlik ihlali)")

    for label, pat in SECRET_PATTERNS:
        if pat.search(text):
            issues.append(f"gizli anahtar/sir deseni ({label})")

    for label, pat in PII_PATTERNS:
        if pat.search(text):
            issues.append(f"kisisel veri/PII deseni ({label})")

    if not is_evidence:
        if scope == "global":
            for slug in active_groups:
                if f"groups/{slug}/" in text or f"../{slug}/" in text:
                    issues.append(f"global alanda aktif grup yolu yasagi (groups/{slug}/)")
        elif scope.startswith("group:"):
            own = scope.split(":", 1)[1]
            for slug in active_groups:
                if slug != own and (f"groups/{slug}/" in text or f"../{slug}/" in text):
                    issues.append(f"capraz kanal referansi yasagi ({slug})")

    return issues


def _today() -> str:
    return _dt.date.today().isoformat()


def _normalize_text(text: str) -> str:
    s = text.strip().translate(_TR_TRANSLIT).lower()
    s = re.sub(r"[^a-z0-9\s]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


_STOPWORDS = {
    "ve",
    "veya",
    "ile",
    "icin",
    "bir",
    "bu",
    "su",
    "da",
    "de",
    "ki",
    "mi",
    "mu",
    "olan",
    "olarak",
    "uzere",
    "yalniz",
    "yalnizca",
    "ancak",
    "gibi",
    "her",
    "tum",
    "daha",
    "en",
}


def _tokens(text: str) -> set[str]:
    return {t for t in _normalize_text(text).split() if len(t) > 2 and t not in _STOPWORDS}


def _similarity_score(query: str, target_text: str) -> float:
    nq = _normalize_text(query)
    nt = _normalize_text(target_text)
    if not nq or not nt:
        return 0.0
    if len(nq) >= 12 and (nq in nt or nt in nq):
        return 0.92
    tq = _tokens(query)
    tt = _tokens(target_text)
    jaccard = len(tq & tt) / len(tq | tt) if (tq and tt) else 0.0
    overlap_q = len(tq & tt) / len(tq) if tq else 0.0
    seq = difflib.SequenceMatcher(None, nq, nt).ratio()
    return round(max(seq, jaccard, 0.85 * overlap_q if len(tq & tt) >= 2 else 0.0), 3)


def _is_active_approved(rec: MemoryRecord) -> bool:
    st = rec.status
    return st == "" or st == "active"


def _load_all_records(
    root: Path,
    *,
    group: str | None = None,
    all_groups: bool = False,
) -> list[MemoryRecord]:
    records: list[MemoryRecord] = []
    brain_dir = root / "brain"
    rules_dir = brain_dir / "rules"
    if rules_dir.is_dir():
        for rf in sorted(rules_dir.glob("*.md")):
            records.extend(parse_memory_file(rf, root, "global").records)
    for fname in ("preferences.md", "decisions.md", "candidates.md", "rejected.md"):
        fpath = brain_dir / fname
        if fpath.is_file():
            records.extend(parse_memory_file(fpath, root, "global").records)

    slugs = list_active_group_slugs(root) if all_groups else ([group] if group else [])
    for slug in slugs:
        g_brain = root / "groups" / slug / "BRAIN.md"
        if g_brain.is_file():
            records.extend(parse_memory_file(g_brain, root, f"group:{slug}").records)
    return records


def _next_id(root: Path, prefix: str, *, group: str | None = None) -> str:
    max_num = 0
    if prefix in ("R", "P", "D", "C"):
        recs = _load_all_records(root, all_groups=False)
        for rec in recs:
            if rec.prefix == prefix:
                try:
                    max_num = max(max_num, int(rec.record_id.split("-", 1)[1]))
                except ValueError:
                    pass
            if prefix == "C":
                aday_ref = _strip_quotes(rec.fields.get("aday", "")).strip()
                if re.fullmatch(r"C-\d+", aday_ref):
                    max_num = max(max_num, int(aday_ref.split("-", 1)[1]))
    elif prefix in ("G", "GC") and group:
        g_brain = root / "groups" / group / "BRAIN.md"
        for rec in parse_memory_file(g_brain, root, f"group:{group}").records:
            if rec.prefix == prefix:
                try:
                    max_num = max(max_num, int(rec.record_id.split("-", 1)[1]))
                except ValueError:
                    pass
            if prefix == "GC":
                aday_ref = _strip_quotes(rec.fields.get("aday", "")).strip()
                if re.fullmatch(r"GC-\d+", aday_ref):
                    max_num = max(max_num, int(aday_ref.split("-", 1)[1]))
    return f"{prefix}-{max_num + 1:03d}"


def _resolve_global_target(root: Path, target: str) -> tuple[Path, str]:
    clean = target.strip().rstrip(".md")
    if clean.startswith("rules/"):
        area = clean.split("/", 1)[1]
        if area not in STAGE_TO_RULE_FILE:
            raise ValueError(f"Gecersiz kural alani: {area!r}; izinli: {sorted(STAGE_TO_RULE_FILE)}")
        return root / "brain" / "rules" / STAGE_TO_RULE_FILE[area], "R"
    if clean in STAGE_TO_RULE_FILE:
        return root / "brain" / "rules" / STAGE_TO_RULE_FILE[clean], "R"
    if clean in ("preferences", "preference"):
        return root / "brain" / "preferences.md", "P"
    if clean in ("decisions", "decision"):
        return root / "brain" / "decisions.md", "D"
    raise ValueError(
        f"Gecersiz global hedef: {target!r} (ornek: rules/workflow, rules/story, preferences, decisions)"
    )


def _format_record_block(rec_id: str, pairs: list[tuple[str, str]]) -> str:
    lines = [f"## {rec_id}"]
    for key, val in pairs:
        lines.append(f"- {key}: {val}")
    return "\n".join(lines)


def _ensure_section_and_append(path: Path, section_heading: str | None, block: str) -> None:
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    lines = text.splitlines()
    if section_heading is None:
        new_text = (text.rstrip() + "\n\n" + block + "\n").lstrip("\n")
        path.write_text(new_text, encoding="utf-8")
        return

    target_norm = normalize_section(section_heading)
    sec_start: int | None = None
    sec_end: int = len(lines)
    in_fence = False
    for idx, line in enumerate(lines):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m_sec = SECTION_HEADING_RE.match(line.strip())
        if m_sec and not RECORD_HEADING_RE.match(line.strip()):
            if sec_start is not None:
                sec_end = idx
                break
            if normalize_section(m_sec.group(1)) == target_norm:
                sec_start = idx

    if sec_start is None:
        base = text.rstrip()
        addition = f"\n\n{section_heading}\n\n{block}\n"
        path.write_text((base + addition).lstrip("\n"), encoding="utf-8")
        return

    # Trim trailing blank lines inside target section before inserting
    insert_at = sec_end
    while insert_at > sec_start + 1 and not lines[insert_at - 1].strip():
        insert_at -= 1
    new_lines = lines[:insert_at] + ["", block] + ([""] if insert_at < len(lines) else []) + lines[insert_at:]
    path.write_text("\n".join(new_lines).rstrip() + "\n", encoding="utf-8")


def _remove_record_block(path: Path, rec: MemoryRecord) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    start_idx = max(0, rec.start_line - 1)
    end_idx = rec.end_line
    while end_idx < len(lines) and not lines[end_idx].strip():
        end_idx += 1
    remaining = lines[:start_idx] + lines[end_idx:]
    path.write_text("\n".join(remaining).rstrip() + "\n", encoding="utf-8")


def _update_record_fields(path: Path, rec: MemoryRecord, updates: dict[str, str]) -> None:
    lines = path.read_text(encoding="utf-8").splitlines()
    start_idx = max(0, rec.start_line - 1)
    end_idx = rec.end_line
    block_lines = lines[start_idx:end_idx]

    field_line_re = re.compile(r"^-\s*([A-Za-zÇĞİÖŞÜçğıöşü0-9 _-]+):\s*(.*)$")
    updated_keys: set[str] = set()
    new_block: list[str] = []
    for bl in block_lines:
        m = field_line_re.match(bl.strip())
        if m:
            nkey = normalize_key(m.group(1))
            if nkey in updates:
                new_block.append(f"- {nkey}: {updates[nkey]}")
                updated_keys.add(nkey)
                continue
        new_block.append(bl)

    for key, val in updates.items():
        if key not in updated_keys:
            new_block.append(f"- {key}: {val}")

    new_lines = lines[:start_idx] + new_block + lines[end_idx:]
    path.write_text("\n".join(new_lines).rstrip() + "\n", encoding="utf-8")


def _snapshot_files(paths: list[Path]) -> dict[Path, str | None]:
    snap: dict[Path, str | None] = {}
    for p in paths:
        snap[p] = p.read_text(encoding="utf-8") if p.is_file() else None
    return snap


def _restore_files(snap: dict[Path, str | None]) -> None:
    for p, content in snap.items():
        if content is None:
            if p.exists():
                p.unlink()
        else:
            p.write_text(content, encoding="utf-8")


def _validate_or_rollback(root: Path, snap: dict[Path, str | None]) -> list[str]:
    from .validate import validate_brain_state

    res = validate_brain_state(root)
    if not res.ok:
        _restore_files(snap)
        return res.errors
    return []


def _find_record_by_id(
    root: Path, rec_id: str, *, group: str | None = None
) -> MemoryRecord | None:
    search_all = group is None and rec_id.startswith(("G-", "GC-"))
    for rec in _load_all_records(root, group=group, all_groups=search_all):
        if rec.record_id == rec_id:
            return rec
    return None


def _check_conflicts(
    root: Path,
    query_text: str,
    *,
    scope: str,
    group: str | None = None,
    threshold: float = 0.65,
) -> list[dict[str, Any]]:
    records = _load_all_records(root, group=group if scope.startswith("group:") else None)
    matches: list[dict[str, Any]] = []
    for rec in records:
        if rec.status in ("superseded", "deprecated", "moved", "approved"):
            continue
        score = _similarity_score(query_text, rec.text)
        if score >= threshold:
            matches.append(
                {
                    "id": rec.record_id,
                    "scope": rec.scope,
                    "status": rec.status or "active(legacy)",
                    "score": score,
                    "text": rec.text,
                    "path": rec.rel_path,
                }
            )
    matches.sort(key=lambda x: x["score"], reverse=True)
    return matches


def _pending_counts(root: Path, group: str | None = None) -> tuple[int, dict[str, int]]:
    cand_path = root / "brain" / "candidates.md"
    global_cnt = (
        sum(
            1
            for rec in parse_memory_file(cand_path, root, "global").records
            if rec.status in ("", "pending")
        )
        if cand_path.is_file()
        else 0
    )
    group_counts: dict[str, int] = {}
    slugs = [group] if group else list_active_group_slugs(root)
    for slug in slugs:
        g_brain = root / "groups" / slug / "BRAIN.md"
        if g_brain.is_file():
            cnt = sum(
                1
                for rec in parse_memory_file(g_brain, root, f"group:{slug}").records
                if rec.prefix == "GC" and rec.section == "pending" and rec.status in ("", "pending")
            )
            if cnt:
                group_counts[slug] = cnt
    return global_cnt, group_counts


def brain_context(
    root: Path,
    *,
    group: str | None = None,
    stage: str | None = None,
    as_json: bool = False,
) -> tuple[int, str]:
    """Assemble isolated active memory context for session start or stage work."""
    if stage and stage not in STAGE_TO_RULE_FILE:
        return 1, f"HATA: Gecersiz stage ({stage!r}); izinli: {sorted(STAGE_TO_RULE_FILE)}"
    if group:
        gdir = root / "groups" / group
        if not gdir.is_dir() or group == "_template":
            return 1, f"HATA: Grup bulunamadi: groups/{group}"

    def serialize_active(rec: MemoryRecord) -> dict[str, Any]:
        # Karar 6: kanit alani genel baglama dahil edilmez.
        item: dict[str, Any] = {
            "id": rec.record_id,
            "scope": rec.scope,
            "status": rec.status or "active(legacy)",
            "text": rec.text,
        }
        for key in ("alan", "tur", "gerekce", "istisna_ettigi"):
            if rec.fields.get(key):
                item[key] = _strip_quotes(rec.fields[key])
        if rec.tags:
            item["etiketler"] = rec.tags
        return item

    preferences = [
        serialize_active(r)
        for r in parse_memory_file(root / "brain" / "preferences.md", root, "global").records
        if _is_active_approved(r)
    ]
    workflow_rules = [
        serialize_active(r)
        for r in parse_memory_file(root / "brain" / "rules" / "workflow.md", root, "global").records
        if _is_active_approved(r)
    ]
    decisions = [
        serialize_active(r)
        for r in parse_memory_file(root / "brain" / "decisions.md", root, "global").records
        if _is_active_approved(r)
    ]

    stage_rules: list[dict[str, Any]] = []
    if stage and stage != "workflow":
        rf = root / "brain" / "rules" / STAGE_TO_RULE_FILE[stage]
        stage_rules = [
            serialize_active(r)
            for r in parse_memory_file(rf, root, "global").records
            if _is_active_approved(r)
        ]

    group_info: dict[str, Any] | None = None
    if group:
        gdir = root / "groups" / group
        gyaml = gdir / "GROUP.yaml"
        gmeta = load_yaml(gyaml.read_text(encoding="utf-8")) if gyaml.is_file() else {}
        parsed_g = parse_memory_file(gdir / "BRAIN.md", root, f"group:{group}")
        g_active = [serialize_active(r) for r in parsed_g.records if r.prefix == "G" and _is_active_approved(r)]
        group_info = {
            "id": group,
            "name": gmeta.get("name", group) if isinstance(gmeta, dict) else group,
            "language": gmeta.get("language", "") if isinstance(gmeta, dict) else "",
            "engine": gmeta.get("engine", "") if isinstance(gmeta, dict) else "",
            "audience": gmeta.get("audience", {}) if isinstance(gmeta, dict) else {},
            "records": g_active,
            "legacy_notes": parsed_g.legacy_bullets if not parsed_g.records else [],
        }

    global_cand_cnt, group_cand_cnts = _pending_counts(root, group=group)
    payload: dict[str, Any] = {
        "global": {
            "preferences": preferences,
            "workflow_rules": workflow_rules,
            "decisions": decisions,
        },
        "stage": {"name": stage, "rules": stage_rules} if stage else None,
        "group": group_info,
        "pending_summary": {
            "global": global_cand_cnt,
            "groups": group_cand_cnts,
        },
    }

    if as_json:
        return 0, json.dumps(payload, ensure_ascii=False, indent=2)

    lines: list[str] = ["=== Brain Context (Aktif Hafiza) ==="]
    lines.append(
        f"[Global] Tercih: {len(preferences)} | Workflow Kurali: {len(workflow_rules)} | Proje Karari: {len(decisions)}"
    )
    for item in workflow_rules + preferences + decisions:
        lines.append(f"- {item['id']}: {item['text']}")

    if stage:
        lines.append(f"\n[Stage: {stage}] Kural: {len(stage_rules)}")
        for item in stage_rules:
            lines.append(f"- {item['id']}: {item['text']}")

    if group_info:
        lines.append(
            f"\n[Grup: {group_info['id']} ({group_info['name']})] "
            f"Dil: {group_info['language']} | Engine: {group_info['engine']}"
        )
        if group_info["audience"]:
            aud = group_info["audience"]
            lines.append(
                f"  Hitap: {aud.get('addressing', '')} | Ton: {aud.get('tone', '')} | Mizah: {aud.get('humor_level', '')}"
            )
        for item in group_info["records"]:
            exc = f" [istisna: {item['istisna_ettigi']}]" if item.get("istisna_ettigi") else ""
            lines.append(f"- {item['id']}{exc}: {item['text']}")
        for leg in group_info["legacy_notes"]:
            lines.append(f"- [legacy] {leg}")

    grp_pending = sum(group_cand_cnts.values())
    lines.append(
        f"\n[Bekleyen Aday Bilgisi (Baglama Yuklenmedi)] Global: {global_cand_cnt} | Grup: {grp_pending}"
    )
    return 0, "\n".join(lines)


def brain_search(
    root: Path,
    query: str,
    *,
    group: str | None = None,
    all_groups: bool = False,
    include_inactive: bool = False,
    as_json: bool = False,
) -> tuple[int, str]:
    """Search global and optional group memory records without using kanit as semantics."""
    records = _load_all_records(root, group=group, all_groups=all_groups)
    results: list[dict[str, Any]] = []
    for rec in records:
        st = rec.status or "active(legacy)"
        if not include_inactive and rec.status in ("superseded", "deprecated", "moved", "approved"):
            continue
        searchable = " ".join(
            part
            for part in (
                rec.text,
                rec.fields.get("gerekce", ""),
                rec.fields.get("alan", ""),
                rec.fields.get("tur", ""),
                " ".join(rec.tags),
            )
            if part
        )
        score = max(_similarity_score(query, rec.text), _similarity_score(query, searchable))
        if score >= 0.25 or _normalize_text(query) in _normalize_text(searchable):
            results.append(
                {
                    "id": rec.record_id,
                    "scope": rec.scope,
                    "status": st,
                    "section": rec.section,
                    "score": score,
                    "text": rec.text,
                    "path": rec.rel_path,
                }
            )
    results.sort(key=lambda x: x["score"], reverse=True)
    if as_json:
        return 0, json.dumps({"query": query, "results": results}, ensure_ascii=False, indent=2)
    if not results:
        return 0, f"Eslesen kayit bulunamadi: {query!r}"
    lines = [f"Arama sonuclari ({len(results)}) — sorgu: {query!r}"]
    for r in results:
        lines.append(f"- [{r['scope']} | {r['status']} | {r['score']:.2f}] {r['id']} ({r['path']}): {r['text']}")
    return 0, "\n".join(lines)


def brain_pending(
    root: Path,
    *,
    group: str | None = None,
    global_only: bool = False,
    as_json: bool = False,
) -> tuple[int, str]:
    """List pending candidates across global brain and group BRAIN.md files."""
    if group and not (root / "groups" / group).is_dir():
        return 1, f"HATA: Grup bulunamadi: groups/{group}"

    items: list[dict[str, Any]] = []
    cand_path = root / "brain" / "candidates.md"
    if cand_path.is_file():
        for rec in parse_memory_file(cand_path, root, "global").records:
            if rec.status not in ("", "pending"):
                continue
            items.append(
                {
                    "id": rec.record_id,
                    "scope": "global",
                    "target": rec.fields.get("hedef") or rec.fields.get("uzmanlik", ""),
                    "type": rec.fields.get("tur", ""),
                    "text": rec.text,
                    "date": rec.fields.get("tarih", ""),
                    "conflict": rec.fields.get("cakisma", "yok"),
                    "path": rec.rel_path,
                }
            )

    if not global_only:
        slugs = [group] if group else list_active_group_slugs(root)
        for slug in slugs:
            g_brain = root / "groups" / slug / "BRAIN.md"
            if not g_brain.is_file():
                continue
            for rec in parse_memory_file(g_brain, root, f"group:{slug}").records:
                if rec.prefix == "GC" and rec.section == "pending" and rec.status in ("", "pending"):
                    items.append(
                        {
                            "id": rec.record_id,
                            "scope": f"group:{slug}",
                            "target": f"groups/{slug}/BRAIN.md",
                            "type": rec.fields.get("tur", ""),
                            "text": rec.text,
                            "date": rec.fields.get("tarih", ""),
                            "conflict": rec.fields.get("cakisma", "yok"),
                            "path": rec.rel_path,
                        }
                    )

    if as_json:
        return 0, json.dumps({"pending": items}, ensure_ascii=False, indent=2)
    if not items:
        return 0, "Onay bekleyen aday yok."
    lines = [f"Onay Bekleyen Adaylar ({len(items)})"]
    for it in items:
        lines.append(
            f"- {it['id']} [{it['scope']} | hedef: {it['target'] or '-'} | tarih: {it['date'] or '-'} | cakisma: {it['conflict']}]: {it['text']}"
        )
    return 0, "\n".join(lines)


def brain_propose(
    root: Path,
    *,
    scope: str,
    target: str,
    rec_type: str,
    text: str,
    rationale: str,
    source: str,
    evidence: str,
    tags: list[str] | tuple[str, ...] = (),
    conflict: str = "yok",
    dry_run: bool = False,
    force: bool = False,
) -> tuple[int, str]:
    """Propose a new pending candidate (C-NNN global or GC-NNN group) after safety & dup checks."""
    active_groups = list_active_group_slugs(root)
    if scope != "global":
        if not scope.startswith("group:"):
            return 1, f"HATA: Gecersiz scope ({scope!r}); 'global' veya 'group:<slug>' olmali"
        gslug = scope.split(":", 1)[1]
        if gslug not in active_groups:
            return 1, f"HATA: Grup bulunamadi: groups/{gslug}"
        target_path = root / "groups" / gslug / "BRAIN.md"
    else:
        try:
            _resolve_global_target(root, target)
        except ValueError as exc:
            return 1, f"HATA: {exc}"
        target_path = root / "brain" / "candidates.md"

    for fname, fval, is_ev in (
        ("oneri", text, False),
        ("gerekce", rationale, False),
        ("kanit", evidence, True),
    ):
        issues = scan_sensitive_text(fval, is_evidence=is_ev, active_groups=active_groups, scope=scope)
        if issues:
            return 1, f"HATA: Gizlilik/izolasyon engeli ({fname}): {'; '.join(issues)}"

    group_for_check = scope.split(":", 1)[1] if scope.startswith("group:") else None
    matches = _check_conflicts(root, text, scope=scope, group=group_for_check, threshold=0.68)
    if matches and not force:
        top = matches[0]
        return (
            1,
            f"HATA: Benzer/celisen kayit tespit edildi: {top['id']} ({top['status']}, skor={top['score']:.2f}): "
            f"{top['text']}\nTekrar eklemek icin --force veya guncellemek icin 'supersede' kullanin.",
        )

    if scope == "global":
        new_id = _next_id(root, "C")
        pairs = [
            ("durum", "pending"),
            ("hedef", target),
            ("tur", rec_type),
            ("oneri", text),
            ("gerekce", rationale),
            ("kaynak", source),
            ("kanit", evidence),
            ("cakisma", conflict),
            ("tarih", _today()),
            ("etiketler", "[" + ", ".join(tags) + "]"),
        ]
        section_heading = None
    else:
        gslug = scope.split(":", 1)[1]
        new_id = _next_id(root, "GC", group=gslug)
        pairs = [
            ("durum", "pending"),
            ("tur", rec_type),
            ("oneri", text),
            ("gerekce", rationale),
            ("kaynak", source),
            ("kanit", evidence),
            ("cakisma", conflict),
            ("tarih", _today()),
            ("etiketler", "[" + ", ".join(tags) + "]"),
        ]
        section_heading = "## Bekleyen Adaylar"

    block = _format_record_block(new_id, pairs)
    if dry_run:
        return 0, f"[DRY-RUN] Yazilacak hedef: {target_path.relative_to(root)}\n{block}"

    snap = _snapshot_files([target_path])
    _ensure_section_and_append(target_path, section_heading, block)
    errs = _validate_or_rollback(root, snap)
    if errs:
        return 1, "HATA: Dogrulama basarisiz (geri alindi):\n- " + "\n- ".join(errs)
    return 0, f"Aday eklendi: {new_id} -> {target_path.relative_to(root)}"


def brain_approve(
    root: Path,
    candidate_id: str | None = None,
    *,
    group: str | None = None,
    target: str | None = None,
    supersedes: str | None = None,
    override_of: str | None = None,
    direct: bool = False,
    scope: str | None = None,
    rec_type: str | None = None,
    text: str | None = None,
    rationale: str | None = None,
    source: str = "kullanici-yonergesi",
    evidence: str | None = None,
    tags: list[str] | tuple[str, ...] = (),
    dry_run: bool = False,
) -> tuple[int, str]:
    """Approve a pending candidate or directly record an explicit user rule if conflict-free."""
    active_groups = list_active_group_slugs(root)
    today = _today()

    if direct:
        if not scope or not text or not rationale or not evidence:
            return 1, "HATA: --direct icin --scope, --text, --rationale ve --evidence zorunludur."
        if scope == "global":
            if not target:
                return 1, "HATA: Global --direct kaydi icin --target zorunludur."
            try:
                dest_path, new_prefix = _resolve_global_target(root, target)
            except ValueError as exc:
                return 1, f"HATA: {exc}"
            dest_section = None
            group_slug = None
        elif scope.startswith("group:"):
            group_slug = scope.split(":", 1)[1]
            if group_slug not in active_groups:
                return 1, f"HATA: Grup bulunamadi: groups/{group_slug}"
            dest_path = root / "groups" / group_slug / "BRAIN.md"
            new_prefix = "G"
            dest_section = "## Aktif Kayıtlar"
        else:
            return 1, f"HATA: Gecersiz scope ({scope!r})"

        for fname, fval, is_ev in (
            ("kural", text, False),
            ("gerekce", rationale, False),
            ("kanit", evidence, True),
        ):
            issues = scan_sensitive_text(fval, is_evidence=is_ev, active_groups=active_groups, scope=scope)
            if issues:
                return 1, f"HATA: Gizlilik/izolasyon engeli ({fname}): {'; '.join(issues)}"

        conflicts = _check_conflicts(root, text, scope=scope, group=group_slug, threshold=0.55)
        if conflicts:
            summary = "; ".join(f"{c['id']} ({c['score']:.2f}: {c['text']})" for c in conflicts[:3])
            return (
                1,
                f"HATA: Cakisan/benzer kayit tespit edildi ({summary}). "
                "Karar 5 geregi dogrudan yazim durduruldu; kullaniciya sorup aday veya supersede kullanin.",
            )

        new_id = _next_id(root, new_prefix, group=group_slug)
        body_key = "karar" if new_prefix == "D" else "kural"
        pairs = [("durum", "active")]
        if new_prefix in ("R", "P", "D"):
            area_val = target.split("/", 1)[1] if target and "/" in target else (target or "workflow")
            pairs.append(("alan", area_val))
        else:
            pairs.append(("tur", rec_type or "kural"))
        pairs.extend(
            [
                (body_key, text),
                ("gerekce", rationale),
                ("kaynak", source),
                ("kanit", evidence),
                ("aday", "dogrudan-onay"),
            ]
        )
        if new_prefix == "G":
            pairs.append(("istisna_ettigi", override_of or ""))
        pairs.extend(
            [
                ("olusturma", today),
                ("onay", today),
                ("guncelleme", today),
                ("yerine_gecer", supersedes or ""),
                ("yerine_gecen", ""),
                ("etiketler", "[" + ", ".join(tags) + "]"),
            ]
        )
        block = _format_record_block(new_id, pairs)
        if dry_run:
            return 0, f"[DRY-RUN] Dogrudan onay -> {dest_path.relative_to(root)}\n{block}"

        snap = _snapshot_files([dest_path])
        _ensure_section_and_append(dest_path, dest_section, block)
        errs = _validate_or_rollback(root, snap)
        if errs:
            return 1, "HATA: Dogrulama basarisiz:\n- " + "\n- ".join(errs)
        return 0, f"Dogrudan onaylandi: {new_id} -> {dest_path.relative_to(root)}"

    if not candidate_id:
        return 1, "HATA: Aday kimligi (ornek: C-001 veya GC-001) veya --direct verilmeli."

    cand = _find_record_by_id(root, candidate_id, group=group)
    if cand is None or (cand.prefix == "C" and cand.path.name != "candidates.md") or (
        cand.prefix == "GC" and cand.section != "pending"
    ):
        return 1, f"HATA: Bekleyen aday bulunamadi: {candidate_id}"
    if cand.status not in ("", "pending"):
        return 1, f"HATA: {candidate_id} bekleyen durumda degil (durum: {cand.status})"

    if cand.prefix == "C":
        chosen_target = target or cand.fields.get("hedef") or (
            f"rules/{cand.fields['uzmanlik']}" if cand.fields.get("uzmanlik") else ""
        )
        if not chosen_target:
            return 1, f"HATA: {candidate_id} icin hedef belirtilmedi (--target)."
        try:
            dest_path, new_prefix = _resolve_global_target(root, chosen_target)
        except ValueError as exc:
            return 1, f"HATA: {exc}"
        dest_section = None
        group_slug = None
        area_val = chosen_target.split("/", 1)[1] if "/" in chosen_target else chosen_target
    else:
        group_slug = cand.scope.split(":", 1)[1]
        dest_path = cand.path
        new_prefix = "G"
        dest_section = "## Aktif Kayıtlar"
        area_val = ""

    new_id = _next_id(root, new_prefix, group=group_slug)
    body_key = "karar" if new_prefix == "D" else "kural"
    cand_text = (text or "").strip() or cand.text
    cand_rationale = (rationale or "").strip() or cand.fields.get("gerekce") or cand.fields.get("kanit") or "Aday onayindan aktarildi"
    cand_source = cand.fields.get("kaynak") or "retro"
    cand_evidence = (evidence or "").strip() or cand.evidence or "aday-onayi"
    cand_created = cand.fields.get("tarih") or today
    cand_tags = list(tags) if tags else cand.tags

    for fname, fval, is_ev in (
        (body_key, cand_text, False),
        ("gerekce", cand_rationale, False),
        ("kanit", cand_evidence, True),
    ):
        issues = scan_sensitive_text(fval, is_evidence=is_ev, active_groups=active_groups, scope=cand.scope)
        if issues:
            return 1, f"HATA: Gizlilik/izolasyon engeli ({fname}): {'; '.join(issues)}"

    old_rec: MemoryRecord | None = None
    if supersedes:
        old_rec = _find_record_by_id(root, supersedes, group=group_slug)
        if old_rec is None:
            return 1, f"HATA: --supersedes hedefi bulunamadi: {supersedes}"

    pairs = [("durum", "active")]
    if new_prefix in ("R", "P", "D"):
        pairs.append(("alan", area_val))
    else:
        pairs.append(("tur", rec_type or cand.fields.get("tur") or "ders"))
    pairs.extend(
        [
            (body_key, cand_text),
            ("gerekce", cand_rationale),
            ("kaynak", cand_source),
            ("kanit", cand_evidence),
            ("aday", candidate_id),
        ]
    )
    if new_prefix == "G":
        pairs.append(("istisna_ettigi", override_of or ""))
    pairs.extend(
        [
            ("olusturma", cand_created),
            ("onay", today),
            ("guncelleme", today),
            ("yerine_gecer", supersedes or ""),
            ("yerine_gecen", ""),
            ("etiketler", "[" + ", ".join(cand_tags) + "]"),
        ]
    )
    block = _format_record_block(new_id, pairs)
    if dry_run:
        return 0, f"[DRY-RUN] {candidate_id} -> {new_id} ({dest_path.relative_to(root)})\n{block}"

    touched = [cand.path, dest_path]
    if old_rec is not None:
        touched.append(old_rec.path)
    snap = _snapshot_files(list(dict.fromkeys(touched)))

    if old_rec is not None:
        _update_record_fields(
            old_rec.path,
            old_rec,
            {"durum": "superseded", "yerine_gecen": new_id, "guncelleme": today},
        )
        # Re-read cand if same file was modified
        if cand.path == old_rec.path:
            cand = _find_record_by_id(root, candidate_id, group=group_slug) or cand

    _update_record_fields(
        cand.path,
        cand,
        {"durum": "approved", "yerine_gecen": new_id, "guncelleme": today},
    )
    _ensure_section_and_append(dest_path, dest_section, block)
    errs = _validate_or_rollback(root, snap)
    if errs:
        return 1, "HATA: Dogrulama basarisiz (geri alindi):\n- " + "\n- ".join(errs)
    return 0, f"Onaylandi: {candidate_id} -> {new_id} ({dest_path.relative_to(root)})"


def brain_reject(
    root: Path,
    candidate_id: str,
    *,
    group: str | None = None,
    reason: str,
    dry_run: bool = False,
) -> tuple[int, str]:
    """Reject a pending candidate without losing its ID history."""
    cand = _find_record_by_id(root, candidate_id, group=group)
    if cand is None or (cand.prefix == "C" and cand.path.name != "candidates.md") or (
        cand.prefix == "GC" and cand.section != "pending"
    ):
        return 1, f"HATA: Reddedilecek bekleyen aday bulunamadi: {candidate_id}"
    if cand.status not in ("", "pending"):
        return 1, f"HATA: {candidate_id} bekleyen durumda degil (durum: {cand.status})"

    active_groups = list_active_group_slugs(root)
    issues = scan_sensitive_text(reason, is_evidence=False, active_groups=active_groups, scope=cand.scope)
    if issues:
        return 1, f"HATA: ret_gerekcesi ihlali: {'; '.join(issues)}"

    today = _today()
    dest_path = root / "brain" / "rejected.md" if cand.prefix == "C" else cand.path
    dest_section = None if cand.prefix == "C" else "## Reddedilenler"

    pairs = [
        ("durum", "rejected"),
        ("tur", cand.fields.get("tur") or "kural"),
        ("oneri", cand.text),
        ("gerekce", cand.fields.get("gerekce", "")),
        ("kaynak", cand.fields.get("kaynak", "retro")),
        ("kanit", cand.evidence or "aday"),
        ("tarih", cand.fields.get("tarih", today)),
        ("ret_tarihi", today),
        ("ret_gerekcesi", reason),
    ]
    block = _format_record_block(candidate_id, pairs)
    if dry_run:
        return 0, f"[DRY-RUN] Reddedilecek: {candidate_id} -> {dest_path.relative_to(root)}\n{block}"

    snap = _snapshot_files(list(dict.fromkeys([cand.path, dest_path])))
    _remove_record_block(cand.path, cand)
    _ensure_section_and_append(dest_path, dest_section, block)
    errs = _validate_or_rollback(root, snap)
    if errs:
        return 1, "HATA: Dogrulama basarisiz (geri alindi):\n- " + "\n- ".join(errs)
    return 0, f"Reddedildi: {candidate_id} -> {dest_path.relative_to(root)}"


def brain_supersede(
    root: Path,
    old_id: str,
    *,
    group: str | None = None,
    text: str,
    rationale: str,
    source: str,
    evidence: str,
    tags: list[str] | tuple[str, ...] = (),
    dry_run: bool = False,
) -> tuple[int, str]:
    """Supersede an active record with a new record without deleting or overwriting the old one."""
    old_rec = _find_record_by_id(root, old_id, group=group)
    if old_rec is None or old_rec.prefix not in ("R", "P", "D", "G"):
        return 1, f"HATA: Onayli kayit bulunamadi: {old_id}"
    if not _is_active_approved(old_rec):
        return 1, f"HATA: Yalniz 'active' kayit superseded edilebilir ({old_id} durumu: {old_rec.status})"

    active_groups = list_active_group_slugs(root)
    for fname, fval, is_ev in (
        ("kural", text, False),
        ("gerekce", rationale, False),
        ("kanit", evidence, True),
    ):
        issues = scan_sensitive_text(fval, is_evidence=is_ev, active_groups=active_groups, scope=old_rec.scope)
        if issues:
            return 1, f"HATA: Gizlilik/izolasyon engeli ({fname}): {'; '.join(issues)}"

    today = _today()
    group_slug = old_rec.scope.split(":", 1)[1] if old_rec.scope.startswith("group:") else None
    new_id = _next_id(root, old_rec.prefix, group=group_slug)
    body_key = "karar" if old_rec.prefix == "D" else "kural"
    pairs = [("durum", "active")]
    if old_rec.prefix in ("R", "P", "D"):
        default_area = old_rec.path.stem if old_rec.prefix == "R" else ("architecture" if old_rec.prefix == "D" else "workflow")
        pairs.append(("alan", old_rec.fields.get("alan", default_area)))
    else:
        pairs.append(("tur", old_rec.fields.get("tur", "ders")))
    pairs.extend(
        [
            (body_key, text),
            ("gerekce", rationale),
            ("kaynak", source),
            ("kanit", evidence),
            ("aday", "dogrudan-onay"),
        ]
    )
    if old_rec.prefix == "G":
        pairs.append(("istisna_ettigi", old_rec.fields.get("istisna_ettigi", "")))
    pairs.extend(
        [
            ("olusturma", today),
            ("onay", today),
            ("guncelleme", today),
            ("yerine_gecer", old_id),
            ("yerine_gecen", ""),
            ("etiketler", "[" + ", ".join(tags or old_rec.tags) + "]"),
        ]
    )
    block = _format_record_block(new_id, pairs)
    dest_section = "## Aktif Kayıtlar" if old_rec.prefix == "G" else None
    if dry_run:
        return 0, f"[DRY-RUN] {old_id} -> superseded by {new_id}\n{block}"

    snap = _snapshot_files([old_rec.path])
    _update_record_fields(
        old_rec.path,
        old_rec,
        {"durum": "superseded", "yerine_gecen": new_id, "guncelleme": today},
    )
    _ensure_section_and_append(old_rec.path, dest_section, block)
    errs = _validate_or_rollback(root, snap)
    if errs:
        return 1, "HATA: Dogrulama basarisiz (geri alindi):\n- " + "\n- ".join(errs)
    return 0, f"Guncellendi (supersede): {old_id} -> {new_id} ({old_rec.rel_path})"


def brain_deprecate(
    root: Path,
    rec_id: str,
    *,
    group: str | None = None,
    reason: str,
    dry_run: bool = False,
) -> tuple[int, str]:
    """Mark an active approved record as deprecated while retaining history."""
    rec = _find_record_by_id(root, rec_id, group=group)
    if rec is None or rec.prefix not in ("R", "P", "D", "G"):
        return 1, f"HATA: Onayli kayit bulunamadi: {rec_id}"
    if not _is_active_approved(rec):
        return 1, f"HATA: Yalniz 'active' kayit deprecated edilebilir ({rec_id} durumu: {rec.status})"

    active_groups = list_active_group_slugs(root)
    issues = scan_sensitive_text(reason, is_evidence=False, active_groups=active_groups, scope=rec.scope)
    if issues:
        return 1, f"HATA: kapanis_gerekcesi ihlali: {'; '.join(issues)}"

    if dry_run:
        return 0, f"[DRY-RUN] {rec_id} ({rec.rel_path}) -> durum: deprecated | gerekce: {reason}"

    snap = _snapshot_files([rec.path])
    _update_record_fields(
        rec.path,
        rec,
        {"durum": "deprecated", "kapanis_gerekcesi": reason, "guncelleme": _today()},
    )
    errs = _validate_or_rollback(root, snap)
    if errs:
        return 1, "HATA: Dogrulama basarisiz (geri alindi):\n- " + "\n- ".join(errs)
    return 0, f"Kapatildi (deprecated): {rec_id} ({rec.rel_path})"


def brain_move(
    root: Path,
    old_id: str,
    *,
    to_target: str,
    group: str | None = None,
    reason: str = "",
    dry_run: bool = False,
) -> tuple[int, str]:
    """Reclassify an active record to another target/scope while preserving audit trail."""
    rec = _find_record_by_id(root, old_id, group=group)
    if rec is None or rec.prefix not in ("R", "P", "D", "G"):
        return 1, f"HATA: Tasinacak onayli kayit bulunamadi: {old_id}"
    if not _is_active_approved(rec):
        return 1, f"HATA: Yalniz 'active' kayit tasinabilir ({old_id} durumu: {rec.status})"

    active_groups = list_active_group_slugs(root)
    if to_target.startswith("group:"):
        dest_slug = to_target.split(":", 1)[1]
        if dest_slug not in active_groups:
            return 1, f"HATA: Hedef grup bulunamadi: groups/{dest_slug}"
        dest_path = root / "groups" / dest_slug / "BRAIN.md"
        new_prefix = "G"
        dest_scope = f"group:{dest_slug}"
        dest_section: str | None = "## Aktif Kayıtlar"
        area_val = ""
    else:
        try:
            dest_path, new_prefix = _resolve_global_target(root, to_target)
        except ValueError as exc:
            return 1, f"HATA: {exc}"
        dest_slug = None
        dest_scope = "global"
        dest_section = None
        area_val = to_target.split("/", 1)[1] if "/" in to_target else to_target

    if dest_path == rec.path:
        return 1, f"HATA: Kaynak ve hedef dosya ayni ({rec.rel_path})."

    for fname, fval, is_ev in (
        ("kural", rec.text, False),
        ("gerekce", rec.fields.get("gerekce", ""), False),
        ("kanit", rec.evidence, True),
    ):
        issues = scan_sensitive_text(fval, is_evidence=is_ev, active_groups=active_groups, scope=dest_scope)
        if issues:
            return 1, f"HATA: Hedef kapsam ihlali ({fname}): {'; '.join(issues)}"

    today = _today()
    new_id = _next_id(root, new_prefix, group=dest_slug)
    new_rel = dest_path.relative_to(root).as_posix()
    body_key = "karar" if new_prefix == "D" else "kural"

    pairs = [("durum", "active")]
    if new_prefix in ("R", "P", "D"):
        pairs.append(("alan", area_val))
    else:
        pairs.append(("tur", rec.fields.get("tur", "ders")))
    pairs.extend(
        [
            (body_key, rec.text),
            ("gerekce", rec.fields.get("gerekce") or reason or f"{old_id} tasinmasi"),
            ("kaynak", rec.fields.get("kaynak", "kullanici-yonergesi")),
            ("kanit", rec.evidence),
            ("aday", rec.fields.get("aday", "dogrudan-onay")),
        ]
    )
    if new_prefix == "G":
        pairs.append(("istisna_ettigi", rec.fields.get("istisna_ettigi", "")))
    pairs.extend(
        [
            ("olusturma", rec.fields.get("olusturma") or rec.fields.get("onay") or today),
            ("onay", rec.fields.get("onay") or today),
            ("guncelleme", today),
            ("yerine_gecer", f"{rec.rel_path}#{old_id}"),
            ("yerine_gecen", ""),
            ("etiketler", "[" + ", ".join(rec.tags) + "]"),
        ]
    )
    block = _format_record_block(new_id, pairs)
    if dry_run:
        return 0, f"[DRY-RUN] {rec.rel_path}#{old_id} -> {new_rel}#{new_id}\n{block}"

    snap = _snapshot_files([rec.path, dest_path])
    old_updates: dict[str, str] = {
        "durum": "moved",
        "yerine_gecen": f"{new_rel}#{new_id}",
        "guncelleme": today,
    }
    if reason:
        old_updates["tasima_gerekcesi"] = reason
    _update_record_fields(rec.path, rec, old_updates)
    _ensure_section_and_append(dest_path, dest_section, block)

    errs = _validate_or_rollback(root, snap)
    if errs:
        return 1, "HATA: Dogrulama basarisiz (geri alindi):\n- " + "\n- ".join(errs)
    return 0, f"Tasindi: {rec.rel_path}#{old_id} -> {new_rel}#{new_id}"

