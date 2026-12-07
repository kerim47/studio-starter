"""Zero-dependency management CLI for media-studio."""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from core.cli.brain import (
        brain_approve,
        brain_context,
        brain_deprecate,
        brain_move,
        brain_pending,
        brain_propose,
        brain_reject,
        brain_search,
        brain_supersede,
        list_active_group_slugs,
        parse_memory_file,
    )
    from core.cli.export_starter import export_starter, verify_export
    from core.cli.media import (
        generate_safe_zone_preview,
        make_contact_sheet,
        measure_loudness,
        normalize_loudness,
        run_full_qa,
        words_to_srt,
    )
    from core.cli.simple_yaml import dump_yaml, load_yaml
    from core.cli.validate import (
        ALLOWED_ENGINES,
        KEBAB_CASE_RE,
        RULE_HEADING_RE,
        VALID_RESEARCH_VERIFICATIONS,
        _strip_code_fences,
        validate_repo,
    )
else:
    from .brain import (
        brain_approve,
        brain_context,
        brain_deprecate,
        brain_move,
        brain_pending,
        brain_propose,
        brain_reject,
        brain_search,
        brain_supersede,
        list_active_group_slugs,
        parse_memory_file,
    )
    from .export_starter import export_starter, verify_export
    from .media import (
        generate_safe_zone_preview,
        make_contact_sheet,
        measure_loudness,
        normalize_loudness,
        run_full_qa,
        words_to_srt,
    )
    from .simple_yaml import dump_yaml, load_yaml
    from .validate import (
        ALLOWED_ENGINES,
        KEBAB_CASE_RE,
        RULE_HEADING_RE,
        VALID_RESEARCH_VERIFICATIONS,
        _strip_code_fences,
        validate_repo,
    )

DEFAULT_ROOT = Path(__file__).resolve().parents[2]
ALL_PLATFORMS = ("youtube", "instagram", "tiktok")


def _has_profile(root: Path) -> bool:
    return (root / "profile" / "PROFILE.md").is_file()


def ensure_groups_link(root: Path) -> None:
    """Kanallar depo disinda yasar; `groups` yoksa ve kanal klasoru varsa linki kurar."""
    link = root / "groups"
    if link.exists() or link.is_symlink():
        return
    env = os.environ.get("MEDIA_STUDIO_KANALLAR")
    # Taze starter, yanindaki klasoru kendiliginden sahiplenmez (baskasinin kanallari olabilir).
    if not env and (root / ".starter-export").is_file() and not _has_profile(root):
        return
    target = Path(env).expanduser().resolve() if env else root.parent / "kanallar"
    if target.is_dir():
        link.symlink_to(target if env else Path("..") / "kanallar", target_is_directory=True)


def cmd_setup(root: Path, kanallar: str | None) -> int:
    """Kanal klasorunu olusturur (yoksa) ve depodaki `groups` linkini ona baglar."""
    link = root / "groups"
    env = os.environ.get("MEDIA_STUDIO_KANALLAR")
    chosen = kanallar or env
    target = Path(chosen).expanduser().resolve() if chosen else (root.parent / "kanallar").resolve()
    if link.is_symlink() or link.exists():
        current = link.resolve() if link.is_symlink() else link
        if current == target:
            print(f"Hazir: groups -> {target}")
            return 0
        print(f"HATA: 'groups' zaten var ve baska yere bakiyor: {current}. Once kaldirin (rm groups).", file=sys.stderr)
        return 1
    target.mkdir(parents=True, exist_ok=True)
    link.symlink_to(Path("..") / "kanallar" if not chosen and target == (root.parent / "kanallar").resolve() else target,
                    target_is_directory=True)
    channels = sorted(p.name for p in target.iterdir() if p.is_dir() and (p / "GROUP.yaml").is_file())
    print(f"Baglandi: groups -> {target}")
    print(f"Bulunan kanallar: {', '.join(channels) if channels else '(yok)'}")
    if not channels:
        print("Ilk kanal: python3 core/cli/studio.py new-group <slug> --name \"Kanal Adi\" --rota @<rota-grubu>")
    return 0


def _today() -> str:
    return _dt.date.today().isoformat()


def _read_key_value_fields(md_text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    current_key: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        if current_key is not None:
            fields[current_key] = "\n".join(buffer).strip()

    for line in md_text.splitlines():
        m = re.match(r"^(?:-\s*)?([A-Za-zÇĞİÖŞÜçğıöşü0-9 _-]+):\s*(.*)$", line)
        if m and not line.startswith("  "):
            flush()
            current_key = m.group(1).strip().lower()
            buffer = [m.group(2).strip()] if m.group(2).strip() else []
        elif current_key is not None and not line.startswith("#"):
            buffer.append(line.strip())
    flush()
    return fields


def _next_episode_number(episodes_dir: Path) -> str:
    max_num = 0
    if episodes_dir.is_dir():
        for child in episodes_dir.iterdir():
            if child.is_dir():
                m = re.match(r"^(\d{3})-", child.name)
                if m:
                    max_num = max(max_num, int(m.group(1)))
    return f"{max_num + 1:03d}"


def cmd_validate(root: Path) -> int:
    res = validate_repo(root)
    for warn in res.warnings:
        print(f"UYARI: {warn}")
    for err in res.errors:
        print(f"HATA: {err}", file=sys.stderr)
    if res.ok:
        print(f"DOGRULAMA BASARILI ({len(res.warnings)} uyari, 0 hata).")
        return 0
    print(f"DOGRULAMA BASARISIZ ({len(res.errors)} hata, {len(res.warnings)} uyari).", file=sys.stderr)
    return 1


def cmd_status(root: Path) -> int:
    if not _has_profile(root) and not list_active_group_slugs(root):
        print("Kurulum yapilmamis: once 'studio-onboarding' ile tanisma")
    if not (root / "groups").is_dir():
        print("UYARI: Kanal klasoru bagli degil. Kurulum: python3 core/cli/studio.py setup [--kanallar <klasor>]")
    state_path = root / "STATE.md"
    state_lines = len(state_path.read_text(encoding="utf-8").splitlines()) if state_path.is_file() else 0
    skills_dir = root / "skills"
    skill_count = len([p for p in skills_dir.iterdir() if p.is_dir()]) if skills_dir.is_dir() else 0

    rule_count = 0
    rules_dir = root / "brain" / "rules"
    if rules_dir.is_dir():
        for rf in rules_dir.glob("*.md"):
            rule_count += sum(
                1
                for r in parse_memory_file(rf, root, "global").records
                if r.status in ("", "active")
            )
    cand_count = 0
    cand_file = root / "brain" / "candidates.md"
    if cand_file.is_file():
        cand_count = sum(
            1
            for r in parse_memory_file(cand_file, root, "global").records
            if r.status in ("", "pending")
        )

    pref_count = 0
    pref_file = root / "brain" / "preferences.md"
    if pref_file.is_file():
        pref_count = sum(
            1
            for r in parse_memory_file(pref_file, root, "global").records
            if r.status in ("", "active")
        )

    dec_count = 0
    dec_file = root / "brain" / "decisions.md"
    if dec_file.is_file():
        dec_count = sum(
            1
            for r in parse_memory_file(dec_file, root, "global").records
            if r.status in ("", "active")
        )

    group_cand_count = 0
    for slug in list_active_group_slugs(root):
        gb = root / "groups" / slug / "BRAIN.md"
        if gb.is_file():
            group_cand_count += sum(
                1
                for r in parse_memory_file(gb, root, f"group:{slug}").records
                if r.prefix == "GC" and r.section == "pending" and r.status in ("", "pending")
            )

    res_dir = root / "brain" / "research"
    research_count = (
        len([p for p in res_dir.glob("*.md") if p.name not in ("README.md", "_template.md")])
        if res_dir.is_dir()
        else 0
    )

    print(
        f"Media Studio Durumu | STATE.md: {state_lines}/80 satir | Skill: {skill_count} | "
        f"Kural: {rule_count} | Tercih: {pref_count} | Karar: {dec_count} | "
        f"Aday: {cand_count + group_cand_count} (global:{cand_count}, grup:{group_cand_count}) | "
        f"Arastirma: {research_count}"
    )
    groups_dir = root / "groups"
    group_dirs = sorted(p for p in groups_dir.iterdir() if p.is_dir() and p.name != "_template" and not p.name.startswith(".")) if groups_dir.is_dir() else []
    if not group_dirs:
        print("Gruplar: henuz grup yok (yeni grup: python3 core/cli/studio.py new-group <slug> --name \"Ad\")")
        return 0

    for gdir in group_dirs:
        gyaml = gdir / "GROUP.yaml"
        plats_str = "-"
        gname = gdir.name
        engine_tag = ""
        if gyaml.is_file():
            gdata = load_yaml(gyaml.read_text(encoding="utf-8"))
            if isinstance(gdata, dict):
                gname = str(gdata.get("name", gdir.name))
                eng = str(gdata.get("engine", "")).strip()
                tool = str(gdata.get("engine_tool", "")).strip()
                if eng:
                    engine_tag = f" [{eng}:{tool}]" if tool else f" [{eng}]"
                plats = gdata.get("platforms", {})
                if isinstance(plats, dict):
                    enabled = [k for k, v in plats.items() if isinstance(v, dict) and v.get("enabled")]
                    plats_str = ",".join(enabled) if enabled else "yok"
        ep_dir = gdir / "episodes"
        eps = sorted(p.name for p in ep_dir.iterdir() if p.is_dir()) if ep_dir.is_dir() else []
        print(f"- {gdir.name} ({gname}){engine_tag} | Platformlar: {plats_str} | Bolumler: {len(eps)}")
    return 0


def cmd_new_group(
    root: Path,
    slug: str,
    name: str,
    rota: str | None,
    lang: str,
    platforms_csv: str,
    engine: str,
    engine_tool: str = "",
) -> int:
    if not KEBAB_CASE_RE.match(slug) or slug.startswith("_"):
        print("HATA: Grup slug degeri kebab-case olmali ve '_' ile baslamamali.", file=sys.stderr)
        return 1
    if engine not in ALLOWED_ENGINES:
        print(f"HATA: Gecersiz engine ({engine!r}); izinli: {sorted(ALLOWED_ENGINES)}", file=sys.stderr)
        return 1
    if not (root / "groups").is_dir():
        print(
            "HATA: Kanal klasoru bagli degil. Once: python3 core/cli/studio.py setup "
            "[--kanallar <klasor>] (varsayilan ../kanallar).",
            file=sys.stderr,
        )
        return 1
    tpl_dir = root / "core" / "templates" / "group"
    target = root / "groups" / slug
    if target.exists():
        print(f"HATA: Grup zaten var: groups/{slug}", file=sys.stderr)
        return 1

    requested = {p.strip().lower() for p in platforms_csv.split(",") if p.strip()}
    unknown = requested - set(ALL_PLATFORMS)
    if unknown:
        print(f"HATA: Gecersiz platform(lar): {sorted(unknown)}", file=sys.stderr)
        return 1

    shutil.copytree(tpl_dir, target)
    gyaml_path = target / "GROUP.yaml"
    gdata = load_yaml(gyaml_path.read_text(encoding="utf-8"))
    assert isinstance(gdata, dict)
    handle = rota if rota else f"@{slug}"
    gdata["id"] = slug
    gdata["name"] = name
    gdata["rota_group"] = handle
    gdata["language"] = lang
    gdata["engine"] = engine
    gdata["engine_tool"] = engine_tool
    for pname in ALL_PLATFORMS:
        pcfg = gdata.get("platforms", {}).get(pname, {})
        if isinstance(pcfg, dict):
            pcfg["enabled"] = pname in requested
            if "handle" in pcfg:
                pcfg["handle"] = handle
    gyaml_path.write_text(dump_yaml(gdata), encoding="utf-8")

    for md_name in ("BRAND.md", "BRAIN.md", "CALENDAR.md"):
        md_path = target / md_name
        text = md_path.read_text(encoding="utf-8").replace("Ornek Grup", name)
        md_path.write_text(text, encoding="utf-8")

    print(f"Olusturuldu: groups/{slug}")
    return cmd_validate(root)


def cmd_new_episode(
    root: Path,
    group: str,
    slug: str,
    title: str,
    num: str | None,
) -> int:
    gdir = root / "groups" / group
    if not gdir.is_dir() or group == "_template":
        print(f"HATA: Grup bulunamadi: groups/{group}", file=sys.stderr)
        return 1
    if not KEBAB_CASE_RE.match(slug):
        print("HATA: Bolum slug degeri kebab-case olmali.", file=sys.stderr)
        return 1

    ep_num = f"{int(num):03d}" if num else _next_episode_number(gdir / "episodes")
    ep_id = f"{ep_num}-{slug}"
    ep_dir = gdir / "episodes" / ep_id
    if ep_dir.exists():
        print(f"HATA: Bolum zaten var: {ep_dir.relative_to(root)}", file=sys.stderr)
        return 1

    for sub in ("audio", "scene", "out", "publish"):
        (ep_dir / sub).mkdir(parents=True, exist_ok=True)
        if sub != "publish":
            (ep_dir / sub / ".gitkeep").write_text("", encoding="utf-8")

    gdata = load_yaml((gdir / "GROUP.yaml").read_text(encoding="utf-8"))
    deliverables = gdata.get("deliverables", ["vertical"]) if isinstance(gdata, dict) else ["vertical"]
    engine = str(gdata.get("engine", "")) if isinstance(gdata, dict) else ""
    engine_tool = str(gdata.get("engine_tool", "")) if isinstance(gdata, dict) else ""

    if engine in ("ai-video", "hybrid"):
        for ai_sub in ("prompts", "clips"):
            (ep_dir / ai_sub).mkdir(parents=True, exist_ok=True)
            (ep_dir / ai_sub / ".gitkeep").write_text("", encoding="utf-8")
        tool_label = engine_tool or engine
        (ep_dir / "prompts" / "shots.md").write_text(
            f"# Sahne Promptlari — {ep_id} ({title})\n\n"
            f"- Arac: `{tool_label}`\n"
            f"- Oran: `9:16` (ortak guvenli alan: ust 250 / alt 480 / sag 150 / sol 60 px)\n\n"
            f"## Sahne 01\n- Stil capasi:\n- Kamera & isik:\n- Hareket & duygu:\n",
            encoding="utf-8",
        )

    meta = {
        "id": ep_id,
        "group": group,
        "title": title,
        "status": "brief",
        "created": _today(),
        "deliverables": deliverables,
        "approvals": {
            "stage1_story": "",
            "stage2_frames": "",
            "stage3_qa": "",
        },
    }
    (ep_dir / "meta.yaml").write_text(dump_yaml(meta), encoding="utf-8")
    (ep_dir / "script.md").write_text(
        f"# {ep_id} — {title}\n\n## Kanca\n\n## Metin\n\n## Kaynaklar\n- Kaynak: [D: ...]\n",
        encoding="utf-8",
    )
    (ep_dir / "qa.md").write_text(
        f"# QA Raporu — {ep_id}\n\n- Tam akis cozme: bekliyor\n- Ses (-14 LUFS / -1.5 dBTP): bekliyor\n- A/V senkron: bekliyor\n- Guvenli alan (9:16): bekliyor\n",
        encoding="utf-8",
    )

    plats = gdata.get("platforms", {}) if isinstance(gdata, dict) else {}
    if isinstance(plats, dict):
        if plats.get("youtube", {}).get("enabled"):
            (ep_dir / "publish" / "youtube.md").write_text(
                f"# YouTube — {title}\n\n- Baslik: {title}\n- Aciklama: \n- Etiketler: \n- Ilk Yorum: \n",
                encoding="utf-8",
            )
        if plats.get("instagram", {}).get("enabled"):
            (ep_dir / "publish" / "instagram.md").write_text(
                f"# Instagram Reels — {title}\n\n- Caption: \n",
                encoding="utf-8",
            )
        if plats.get("tiktok", {}).get("enabled"):
            (ep_dir / "publish" / "tiktok.md").write_text(
                f"# TikTok — {title}\n\n- Caption: \n",
                encoding="utf-8",
            )

    print(f"Olusturuldu: groups/{group}/episodes/{ep_id}")
    return cmd_validate(root)


def cmd_pack_rota(
    root: Path,
    group: str,
    episode: str,
    publish_at: str,
    media: str,
) -> int:
    gdir = root / "groups" / group
    ep_dir = gdir / "episodes" / episode
    if not ep_dir.is_dir():
        print(f"HATA: Bolum bulunamadi: groups/{group}/episodes/{episode}", file=sys.stderr)
        return 1

    gdata = load_yaml((gdir / "GROUP.yaml").read_text(encoding="utf-8"))
    meta = load_yaml((ep_dir / "meta.yaml").read_text(encoding="utf-8"))
    assert isinstance(gdata, dict) and isinstance(meta, dict)

    plats_cfg = gdata.get("platforms", {})
    enabled_accounts: list[str] = []
    platforms_doc: dict[str, Any] = {}

    yt_fields: dict[str, str] = {}
    yt_md = ep_dir / "publish" / "youtube.md"
    if yt_md.is_file():
        yt_fields = _read_key_value_fields(yt_md.read_text(encoding="utf-8"))

    ig_fields: dict[str, str] = {}
    ig_md = ep_dir / "publish" / "instagram.md"
    if ig_md.is_file():
        ig_fields = _read_key_value_fields(ig_md.read_text(encoding="utf-8"))

    tt_fields: dict[str, str] = {}
    tt_md = ep_dir / "publish" / "tiktok.md"
    if tt_md.is_file():
        tt_fields = _read_key_value_fields(tt_md.read_text(encoding="utf-8"))

    if isinstance(plats_cfg, dict):
        yt_cfg = plats_cfg.get("youtube", {})
        if isinstance(yt_cfg, dict) and yt_cfg.get("enabled"):
            enabled_accounts.append("youtube")
            yt_slot: dict[str, Any] = {}
            if yt_cfg.get("privacy"):
                yt_slot["privacy"] = yt_cfg["privacy"]
            if yt_cfg.get("playlist"):
                yt_slot["playlist"] = yt_cfg["playlist"]
            if yt_slot:
                platforms_doc["youtube"] = yt_slot

        ig_cfg = plats_cfg.get("instagram", {})
        if isinstance(ig_cfg, dict) and ig_cfg.get("enabled"):
            enabled_accounts.append("instagram")
            if ig_fields.get("caption"):
                platforms_doc["instagram"] = {"caption": ig_fields["caption"]}

        tt_cfg = plats_cfg.get("tiktok", {})
        if isinstance(tt_cfg, dict) and tt_cfg.get("enabled"):
            enabled_accounts.append("tiktok")
            tt_slot: dict[str, Any] = {}
            if tt_fields.get("caption"):
                tt_slot["caption"] = tt_fields["caption"]
            if tt_cfg.get("privacy"):
                tt_slot["privacy"] = tt_cfg["privacy"]
            if tt_cfg.get("mode"):
                tt_slot["mode"] = tt_cfg["mode"]
            if tt_slot:
                platforms_doc["tiktok"] = tt_slot

    tags_raw = yt_fields.get("etiketler", "")
    tags = [t.strip() for t in re.split(r"[,\n]+", tags_raw) if t.strip()]

    rota_doc: dict[str, Any] = {
        "schema": "rota.post/v1",
        "group": gdata.get("rota_group", group),
        "accounts": enabled_accounts,
        "media": media,
        "publish_at": publish_at,
        "title": yt_fields.get("baslik") or meta.get("title", episode),
        "description": yt_fields.get("aciklama") or ig_fields.get("caption") or "",
        "tags": tags,
        "first_comment": yt_fields.get("ilk yorum", ""),
    }
    if platforms_doc:
        rota_doc["platforms"] = platforms_doc

    out_path = ep_dir / "publish" / "rota.yaml"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(dump_yaml(rota_doc), encoding="utf-8")
    print(f"Paket yazildi: {out_path.relative_to(root)}")
    return cmd_validate(root)


def cmd_archive_state(root: Path, month: str | None, keep: int) -> int:
    state_path = root / "STATE.md"
    if not state_path.is_file():
        print("HATA: STATE.md bulunamadi", file=sys.stderr)
        return 1

    lines = state_path.read_text(encoding="utf-8").splitlines()
    sec_idx = None
    next_sec_idx = len(lines)
    for idx, line in enumerate(lines):
        if line.strip().startswith("## Son Gelişmeler") or line.strip().startswith("## Son Gelismeler"):
            sec_idx = idx
        elif sec_idx is not None and idx > sec_idx and line.startswith("## "):
            next_sec_idx = idx
            break

    if sec_idx is None:
        print("STATE.md icinde '## Son Gelişmeler' bolumu yok; arsivlenecek satir bulunamadi.")
        return 0

    bullets = [l for l in lines[sec_idx + 1 : next_sec_idx] if l.strip().startswith("- ")]
    if len(bullets) <= keep:
        print(f"Arsivleme gerekmiyor ({len(bullets)} kayit <= keep={keep}).")
        return 0

    to_archive = bullets[:-keep] if keep > 0 else bullets
    kept_bullets = bullets[-keep:] if keep > 0 else []

    target_month = month or _today()[:7]
    log_path = root / "docs" / "log" / f"{target_month}.md"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    existing = log_path.read_text(encoding="utf-8") if log_path.is_file() else f"# Günlük Arşiv — {target_month}\n\n"
    addition = f"\n## Arşivlenen Kayıtlar ({_today()})\n" + "\n".join(to_archive) + "\n"
    log_path.write_text(existing.rstrip() + "\n" + addition, encoding="utf-8")

    new_lines = lines[: sec_idx + 1] + kept_bullets + [""] + lines[next_sec_idx:]
    state_path.write_text("\n".join(new_lines).rstrip() + "\n", encoding="utf-8")
    print(f"{len(to_archive)} kayit {log_path.relative_to(root)} dosyasina tasindi.")
    return cmd_validate(root)


def cmd_qa(video: Path, ref: Path | None, loop: bool, report: Path | None) -> int:
    res = run_full_qa(video, reference_audio=ref, check_loop=loop, report_path=report)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["ok"] else 1


def cmd_loudness(media_path: Path, normalize_out: Path | None) -> int:
    if normalize_out is not None:
        res = normalize_loudness(media_path, normalize_out)
    else:
        res = measure_loudness(media_path)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["passes_r001"] else 1


def cmd_srt(words_json: Path, output_srt: Path, max_words: int, max_chars: int) -> int:
    data = json.loads(words_json.read_text(encoding="utf-8"))
    srt_text = words_to_srt(data, max_words=max_words, max_chars=max_chars)
    output_srt.parent.mkdir(parents=True, exist_ok=True)
    output_srt.write_text(srt_text, encoding="utf-8")
    print(f"SRT yazildi: {output_srt}")
    return 0


def cmd_safe_zone(input_path: Path, output_path: Path, frame_time: float) -> int:
    out = generate_safe_zone_preview(input_path, output_path, frame_time=frame_time)
    print(f"Guvenli alan onizlemesi: {out}")
    return 0


def cmd_contact_sheet(images: list[Path], output_path: Path, cols: int) -> int:
    out = make_contact_sheet(images, output_path, cols=cols)
    print(f"Kontak sayfasi: {out}")
    return 0


def cmd_new_research(
    root: Path,
    slug: str,
    topic: str,
    verification: str,
    sources: list[str],
    tags_csv: str,
) -> int:
    if not KEBAB_CASE_RE.match(slug):
        print("HATA: Arastirma slug degeri kebab-case olmali.", file=sys.stderr)
        return 1
    if verification not in VALID_RESEARCH_VERIFICATIONS:
        print(f"HATA: Gecersiz verification: {verification!r}", file=sys.stderr)
        return 1
    if verification == "verified":
        print(
            "HATA: Bos arastirma sablonu dogrudan 'verified' acilamaz. Once 'draft' veya 'partial' acin, "
            "gercek kaynaklari + '[D: ...]' olgularini dogrulayip 'verified_at'/'verified_by' alanlarini isleyin.",
            file=sys.stderr,
        )
        return 1
    today = _today()
    res_id = f"{today}-{slug}"
    out_path = root / "brain" / "research" / f"{res_id}.md"
    if out_path.exists():
        print(f"HATA: Arastirma dosyasi zaten var: {out_path.relative_to(root)}", file=sys.stderr)
        return 1

    src_list = [s.strip() for s in sources if s.strip()] or ["Birincil kaynak eklenecek [V]"]
    tag_list = [t.strip() for t in tags_csv.split(",") if t.strip()] or [slug]
    fm = {
        "id": res_id,
        "topic": topic,
        "date": today,
        "verification": verification,
        "sources": src_list,
        "tags": tag_list,
    }
    body = (
        f"---\n{dump_yaml(fm).rstrip()}\n---\n\n"
        f"# {topic}\n\n"
        "## 1. Doğrulanmış Olgular (`[D]`)\n- \n\n"
        "## 2. İnsan Gözlemleri ve Gündelik Bağlantılar\n- \n\n"
        "## 3. Telif, Kamu Malı, Çeviri ve Ses Hakları Notu\n"
        "- Eserin telif durumu:\n- Çeviri / uyarlama hakkı:\n- Ses kaydı / icra hakkı:\n\n"
        "## 4. Tarafsız Özet\n- \n"
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(body, encoding="utf-8")
    print(f"Olusturuldu: {out_path.relative_to(root)}")
    return cmd_validate(root)


def build_parser() -> argparse.ArgumentParser:
    root_opt = argparse.ArgumentParser(add_help=False)
    root_opt.add_argument("--root", type=Path, default=argparse.SUPPRESS, help="Depo kok dizini")

    parser = argparse.ArgumentParser(prog="studio.py", description="Media Studio CLI")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="Depo kok dizini")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("validate", parents=[root_opt], help="Mimari, skill, sema ve gizlilik denetimi yapar")
    sub.add_parser("status", parents=[root_opt], help="Studio ozet durumunu gosterir")
    p_setup = sub.add_parser("setup", parents=[root_opt], help="Kanal klasorunu olusturur ve groups linkini kurar")
    p_setup.add_argument("--kanallar", default=None, help="Kanal klasoru (varsayilan ../kanallar; Drive klasoru da olur)")

    p_grp = sub.add_parser("new-group", parents=[root_opt], help="Standart sablondan yeni marka grubu acar")
    p_grp.add_argument("slug")
    p_grp.add_argument("--name", required=True)
    p_grp.add_argument("--rota", default=None)
    p_grp.add_argument("--lang", default="tr")
    p_grp.add_argument("--platforms", default="youtube,instagram,tiktok")
    p_grp.add_argument("--engine", default="remotion-threejs")
    p_grp.add_argument("--engine-tool", default="")

    p_ep = sub.add_parser("new-episode", parents=[root_opt], help="Grup altinda yeni bolum klasoru acar")
    p_ep.add_argument("group")
    p_ep.add_argument("slug")
    p_ep.add_argument("--title", required=True)
    p_ep.add_argument("--num", default=None)

    p_pack = sub.add_parser("pack-rota", parents=[root_opt], help="Bolumden rota.post/v1 YAML paketi uretir")
    p_pack.add_argument("group")
    p_pack.add_argument("episode")
    p_pack.add_argument("--publish-at", default="draft")
    p_pack.add_argument("--media", default="final.mp4")

    p_arc = sub.add_parser("archive-state", parents=[root_opt], help="STATE.md eski maddelerini docs/log/ altina tasir")
    p_arc.add_argument("--month", default=None)
    p_arc.add_argument("--keep", type=int, default=10)

    p_qa = sub.add_parser("qa", parents=[root_opt], help="Video uzerinde teknik QA kontrollerini calistirir")
    p_qa.add_argument("video", type=Path)
    p_qa.add_argument("--ref", type=Path, default=None)
    p_qa.add_argument("--loop", action="store_true")
    p_qa.add_argument("--report", type=Path, default=None)

    p_loud = sub.add_parser("loudness", parents=[root_opt], help="Ses/video LUFS olcumu ve R-001 normalizasyonu")
    p_loud.add_argument("media", type=Path)
    p_loud.add_argument("--normalize", type=Path, default=None)

    p_srt = sub.add_parser("srt", parents=[root_opt], help="Kelime zamanlarindan SRT altyazi uretir")
    p_srt.add_argument("words", type=Path)
    p_srt.add_argument("-o", "--output", type=Path, required=True)
    p_srt.add_argument("--max-words", type=int, default=8)
    p_srt.add_argument("--max-chars", type=int, default=48)

    p_sz = sub.add_parser("safe-zone", parents=[root_opt], help="9:16 ortak guvenli alan onizlemesi cizer")
    p_sz.add_argument("input", type=Path)
    p_sz.add_argument("-o", "--output", type=Path, required=True)
    p_sz.add_argument("--time", type=float, default=0.0)

    p_cs = sub.add_parser("contact-sheet", parents=[root_opt], help="Karelerden kontak sayfasi olusturur")
    p_cs.add_argument("-o", "--output", type=Path, required=True)
    p_cs.add_argument("--cols", type=int, default=3)
    p_cs.add_argument("images", nargs="+", type=Path)

    p_res = sub.add_parser("new-research", parents=[root_opt], help="brain/research/ altinda ortak arastirma kaydi acar")
    p_res.add_argument("slug")
    p_res.add_argument("--topic", required=True)
    p_res.add_argument("--verification", default="draft", choices=sorted(VALID_RESEARCH_VERIFICATIONS))
    p_res.add_argument("--source", action="append", default=[])
    p_res.add_argument("--tags", default="")

    p_exp = sub.add_parser("export-starter", parents=[root_opt], help="Kisisel veri icermeyen dagitilabilir kopya uretir")
    p_exp.add_argument("hedef", type=Path)
    p_exp.add_argument("--force", action="store_true", help="Yalniz onceki export'u silip yeniden uretir")

    p_brain = sub.add_parser("brain", parents=[root_opt], help="Kalici Brain Memory System komutlari")
    bsub = p_brain.add_subparsers(dest="brain_cmd", required=True)

    pb_ctx = bsub.add_parser("context", parents=[root_opt], help="Oturum/asama icin aktif hafiza baglamini derler")
    pb_ctx.add_argument("--group", default=None)
    pb_ctx.add_argument("--stage", default=None)
    pb_ctx.add_argument("--json", action="store_true", dest="as_json")

    pb_src = bsub.add_parser("search", parents=[root_opt], help="Mevcut hafizada tekrar/cakisma arar")
    pb_src.add_argument("query")
    pb_src.add_argument("--group", default=None)
    pb_src.add_argument("--all-groups", action="store_true")
    pb_src.add_argument("--include-inactive", action="store_true")
    pb_src.add_argument("--json", action="store_true", dest="as_json")

    pb_pnd = bsub.add_parser("pending", parents=[root_opt], help="Global ve grup onay bekleyen adaylari listeler")
    pb_pnd.add_argument("--group", default=None)
    pb_pnd.add_argument("--global-only", action="store_true")
    pb_pnd.add_argument("--json", action="store_true", dest="as_json")

    pb_prp = bsub.add_parser("propose", parents=[root_opt], help="Yeni onay bekleyen aday (C-NNN/GC-NNN) onerir")
    pb_prp.add_argument("--scope", required=True, help="'global' veya 'group:<slug>'")
    pb_prp.add_argument("--target", default="rules/workflow")
    pb_prp.add_argument("--type", default="kural", dest="rec_type")
    pb_prp.add_argument("--text", required=True)
    pb_prp.add_argument("--rationale", required=True)
    pb_prp.add_argument("--source", default="retro")
    pb_prp.add_argument("--evidence", required=True)
    pb_prp.add_argument("--tags", default="")
    pb_prp.add_argument("--conflict", default="yok")
    pb_prp.add_argument("--dry-run", action="store_true")
    pb_prp.add_argument("--force", action="store_true")

    pb_app = bsub.add_parser("approve", parents=[root_opt], help="Adayi onaylar veya dogrudan acik kurali kaydeder")
    pb_app.add_argument("candidate_id", nargs="?", default=None)
    pb_app.add_argument("--group", default=None)
    pb_app.add_argument("--target", default=None)
    pb_app.add_argument("--supersedes", default=None)
    pb_app.add_argument("--override-of", default=None)
    pb_app.add_argument("--direct", action="store_true")
    pb_app.add_argument("--scope", default=None)
    pb_app.add_argument("--type", default=None, dest="rec_type")
    pb_app.add_argument("--text", default=None)
    pb_app.add_argument("--rationale", default=None)
    pb_app.add_argument("--source", default="kullanici-yonergesi")
    pb_app.add_argument("--evidence", default=None)
    pb_app.add_argument("--tags", default="")
    pb_app.add_argument("--dry-run", action="store_true")

    pb_rej = bsub.add_parser("reject", parents=[root_opt], help="Bekleyen adayi reddeder")
    pb_rej.add_argument("candidate_id")
    pb_rej.add_argument("--group", default=None)
    pb_rej.add_argument("--reason", required=True)
    pb_rej.add_argument("--dry-run", action="store_true")

    pb_sup = bsub.add_parser("supersede", parents=[root_opt], help="Aktif kaydi tarihcesini koruyarak yeniler")
    pb_sup.add_argument("old_id")
    pb_sup.add_argument("--group", default=None)
    pb_sup.add_argument("--text", required=True)
    pb_sup.add_argument("--rationale", required=True)
    pb_sup.add_argument("--source", default="kullanici-yonergesi")
    pb_sup.add_argument("--evidence", required=True)
    pb_sup.add_argument("--tags", default="")
    pb_sup.add_argument("--dry-run", action="store_true")

    pb_dep = bsub.add_parser("deprecate", parents=[root_opt], help="Aktif kaydi silmeden kullanim disi birakir")
    pb_dep.add_argument("rec_id")
    pb_dep.add_argument("--group", default=None)
    pb_dep.add_argument("--reason", required=True)
    pb_dep.add_argument("--dry-run", action="store_true")

    pb_mov = bsub.add_parser("move", parents=[root_opt], help="Yanlis siniflandirilan kaydi iz birakarak tasir")
    pb_mov.add_argument("old_id")
    pb_mov.add_argument("--to", required=True, dest="to_target")
    pb_mov.add_argument("--group", default=None)
    pb_mov.add_argument("--reason", default="")
    pb_mov.add_argument("--dry-run", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = args.root.resolve()
    # validate salt okunurdur; link yalniz kanal kullanan komutlarda kurulur.
    if args.cmd in ("status", "new-group", "new-episode", "pack-rota", "brain"):
        ensure_groups_link(root)
    if args.cmd == "setup":
        return cmd_setup(root, args.kanallar)
    if args.cmd == "validate":
        return cmd_validate(root)
    if args.cmd == "status":
        return cmd_status(root)
    if args.cmd == "new-group":
        return cmd_new_group(
            root,
            args.slug,
            args.name,
            args.rota,
            args.lang,
            args.platforms,
            args.engine,
            args.engine_tool,
        )
    if args.cmd == "new-episode":
        return cmd_new_episode(root, args.group, args.slug, args.title, args.num)
    if args.cmd == "pack-rota":
        return cmd_pack_rota(root, args.group, args.episode, args.publish_at, args.media)
    if args.cmd == "archive-state":
        return cmd_archive_state(root, args.month, args.keep)
    if args.cmd == "qa":
        return cmd_qa(args.video, args.ref, args.loop, args.report)
    if args.cmd == "loudness":
        return cmd_loudness(args.media, args.normalize)
    if args.cmd == "srt":
        return cmd_srt(args.words, args.output, args.max_words, args.max_chars)
    if args.cmd == "safe-zone":
        return cmd_safe_zone(args.input, args.output, args.time)
    if args.cmd == "contact-sheet":
        return cmd_contact_sheet(args.images, args.output, args.cols)
    if args.cmd == "new-research":
        return cmd_new_research(root, args.slug, args.topic, args.verification, args.source, args.tags)
    if args.cmd == "export-starter":
        rc = export_starter(root, args.hedef, force=args.force)
        return rc if rc != 0 else verify_export(args.hedef.expanduser().resolve())
    if args.cmd == "brain":
        tag_list = [t.strip() for t in getattr(args, "tags", "").split(",") if t.strip()]
        bcmd = args.brain_cmd
        if bcmd == "context":
            rc, out = brain_context(root, group=args.group, stage=args.stage, as_json=args.as_json)
        elif bcmd == "search":
            rc, out = brain_search(
                root,
                args.query,
                group=args.group,
                all_groups=args.all_groups,
                include_inactive=args.include_inactive,
                as_json=args.as_json,
            )
        elif bcmd == "pending":
            rc, out = brain_pending(
                root, group=args.group, global_only=args.global_only, as_json=args.as_json
            )
        elif bcmd == "propose":
            rc, out = brain_propose(
                root,
                scope=args.scope,
                target=args.target,
                rec_type=args.rec_type,
                text=args.text,
                rationale=args.rationale,
                source=args.source,
                evidence=args.evidence,
                tags=tag_list,
                conflict=args.conflict,
                dry_run=args.dry_run,
                force=args.force,
            )
        elif bcmd == "approve":
            rc, out = brain_approve(
                root,
                args.candidate_id,
                group=args.group,
                target=args.target,
                supersedes=args.supersedes,
                override_of=args.override_of,
                direct=args.direct,
                scope=args.scope,
                rec_type=args.rec_type,
                text=args.text,
                rationale=args.rationale,
                source=args.source,
                evidence=args.evidence,
                tags=tag_list,
                dry_run=args.dry_run,
            )
        elif bcmd == "reject":
            rc, out = brain_reject(
                root,
                args.candidate_id,
                group=args.group,
                reason=args.reason,
                dry_run=args.dry_run,
            )
        elif bcmd == "supersede":
            rc, out = brain_supersede(
                root,
                args.old_id,
                group=args.group,
                text=args.text,
                rationale=args.rationale,
                source=args.source,
                evidence=args.evidence,
                tags=tag_list,
                dry_run=args.dry_run,
            )
        elif bcmd == "deprecate":
            rc, out = brain_deprecate(
                root,
                args.rec_id,
                group=args.group,
                reason=args.reason,
                dry_run=args.dry_run,
            )
        elif bcmd == "move":
            rc, out = brain_move(
                root,
                args.old_id,
                to_target=args.to_target,
                group=args.group,
                reason=args.reason,
                dry_run=args.dry_run,
            )
        else:
            return 1
        stream = sys.stdout if rc == 0 else sys.stderr
        print(out, file=stream)
        return rc
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
