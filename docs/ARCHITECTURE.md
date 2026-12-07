# Mimari Sözleşme (`media-studio`)

Bu belge, `AGENTS.md` haritasının teknik ayrıntılarını ve dosya şemalarını tanımlar.

## 1. Dört Katmanlı Yapı

1. **Giriş Sözleşmesi (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `STATE.md`):**
   - Tüm AI araçları aynı haritadan (`AGENTS.md`) beslenir.
   - `CLAUDE.md` ve `GEMINI.md` yalnızca 30 satırı geçmeyen köprülerdir.
   - `STATE.md` maksimum 80 satırla sınırlandırılmıştır; eski gelişmeler `docs/log/YYYY-MM.md` arşivine aktarılır.
2. **Repo-İçi Skill'ler (`skills/`):**
   - 7 modüler skill (`video-brief-story`, `video-audio`, `video-render-remotion`, `video-produce-ai`, `video-qa`, `social-publish-rota`, `group-setup`).
   - `.claude/skills`, `.agents/skills`, `.gemini/skills` ve `.codex/skills` göreli symlink olarak `../skills` dizinini gösterir.
3. **Ortak Çekirdek (`core/`):**
   - `core/cli/`: Python 3 stdlib ile yazılmış yönetim CLI'ı (`studio.py`), minimal YAML okuyucu/yazıcı (`simple_yaml.py`) ve anti-drift doğrulayıcı (`validate.py`).
   - `core/engine-remotion/`: Tüm grupların paylaştığı tek Remotion + Three.js motoru.
4. **Marka Grupları (`groups/<slug>/`):**
   - Her grup bağımsız bir marka kimliğidir ve Rota Studio'daki Grup ile birebir eşleşir.
   - İçerik depo dışında yaşar (`groups` → `../kanallar` linki); şablon `core/templates/group/`, kanal kompozisyonları `groups/<slug>/remotion/`.

## 2. Dosya Şemaları

### A. `groups/<slug>/GROUP.yaml`
```yaml
id: ornek-kanal
name: "Örnek Kanal"
rota_group: "@ornek-kanal"
language: tr
engine: remotion-threejs
engine_tool: ""
style:
  primary: "2d-character+painted-3d-ink"
  allow_alternatives: true
rights:
  mode: "original-or-licensed"
  check_translation_and_adaptation: true
  check_audio_recording_rights: true
flexible_duration: true
formats:
  - history-short
audience:
  locale: tr-TR
  addressing: "sakin-sen"
  tone: "hikayeci, merakli, Turkiye-gundelik-hayatina-baglayan"
  humor_level: light
  narrative_style: "tarih-ve-insan-hikayesi"
  engagement_hook: "kapanis-sorusu"
voice:
  provider: elevenlabs
  voice_id: "ornek-ses"
  target_lufs: -14
deliverables:
  - vertical
platforms:
  youtube:
    enabled: true
    handle: "@ornek-kanal"
    format: shorts
    privacy: public
    playlist: "Örnek Liste"
    first_comment: true
    ai_disclosure: true
  instagram:
    enabled: true
    handle: "@ornek-kanal"
    format: reels
    max_sec: 90
  tiktok:
    enabled: true
    handle: "@ornek-kanal"
    format: video
    mode: draft
    privacy: SELF_ONLY
    ai_disclosure: true
```

Zorunlu alanlar: `id` (klasör adıyla aynı), `name`, `rota_group`, `language`, `engine`, `platforms`.
- `engine` izinli değerleri: `remotion-threejs`, `remotion-2d`, `hyperframes`, `ai-video`, `hybrid`, `ffmpeg-cut` (`engine_tool` isteğe bağlı metindir, örn. `higgsfield`, `veo`, `kling`).
- `ai-video` / `hybrid` grupları `core/engine-remotion/` dosyalarına dokunmaz; bölüm altında `prompts/` ve `clips/` kullanır (`video-produce-ai`).
- `audience` bloğu (`locale`, `addressing`, `tone`, `humor_level`, `narrative_style`, `engagement_hook`) grubun üslubunu ve yerel hitabını belirler.
- `style` (`primary`, `allow_alternatives`), `rights` (`mode`, `check_translation_and_adaptation`, `check_audio_recording_rights`), `flexible_duration` ve `formats` isteğe bağlı grup profili alanlarıdır.
- **Çapraz kanal izolasyonu:** Bir grup klasörü başka bir aktif grubun yoluna (`groups/<other>/`) referans veremez; ortak bilgiler yalnızca `brain/` ve `brain/research/` üzerinden paylaşılır.
- `platforms` altında yalnız `youtube`, `instagram`, `tiktok` anahtarları bulunabilir ve her biri boolean `enabled` alanı taşımalıdır.

### B. `groups/<slug>/episodes/<NNN-slug>/meta.yaml`
```yaml
id: "001-ornek-bolum"
group: "ornek-kanal"
title: "Örnek Bölüm Başlığı"
status: brief
created: "2026-12-06"
deliverables:
  - vertical
approvals:
  stage1_story: ""
  stage2_frames: ""
  stage3_qa: ""
```

Geçerli `status` değerleri: `idea`, `brief`, `script`, `audio`, `scene`, `render`, `qa`, `ready`, `scheduled`, `published`, `archived`.

### C. `publish/rota.yaml` (`rota.post/v1`)
Rota Studio gönderi belgesi şemasıyla tam uyumludur (`schema: rota.post/v1`):

```yaml
schema: rota.post/v1
group: "@ornek-kanal"
accounts:
  - youtube
  - instagram
  - tiktok
media: final.mp4
publish_at: draft
title: "Video Başlığı"
description: |
  Ana açıklama metni ve kaynaklar.
tags:
  - tarih
  - hikaye
first_comment: "İlk sabit yorum metni"
platforms:
  youtube:
    privacy: public
    playlist: "Örnek Liste"
  instagram:
    caption: |
      Instagram Reels açıklaması #etiket
  tiktok:
    caption: "Kısa TikTok kancası #etiket"
    privacy: SELF_ONLY
    mode: draft
```

## 3. Anti-Drift Doğrulama Kuralları

`python3 core/cli/studio.py validate` şu ihlalleri yakalar ve başarısız olur:
- Kök dizine izinsiz dosya/klasör eklenmesi
- `STATE.md` > 80 satır veya köprü dosyaların (`CLAUDE.md`, `GEMINI.md`) > 30 satır olması
- Skill, `AGENTS.md` veya `docs/` içinde kişisel mutlak yol ya da üretici/model adı geçmesi
- `brain/` içinde mükerrer `R-NNN`, `P-NNN` veya `C-NNN` kimliği
- `groups/` içinde `package.json` / `node_modules` bulunması veya şema ihlali
- `.env`, anahtar dosyaları, kişisel belge adları veya gizli token desenlerinin repoya sızması

## 4. Kalıcı Hafıza Sistemi Şeması

### A. Kimlik Ön Ekleri ve Kapsamlar

| Ön Ek | Konum | Kapsam |
|---|---|---|
| `R-NNN` | `brain/rules/<alan>.md` (`workflow`, `story`, `audio`, `animation`, `qa`, `publish`) | Global çalışma ve alan kuralları |
| `P-NNN` | `brain/preferences.md` | Genel kullanıcı tercihleri (`workflow`, `style`, `communication`, `qa`, `publish`) |
| `D-NNN` | `brain/decisions.md` | Proje ve mimari kararları |
| `C-NNN` | `brain/candidates.md` & `brain/rejected.md` *(ortak ID uzayı)* | Global onay bekleyen / reddedilen adaylar |
| `G-NNN` | `groups/<slug>/BRAIN.md` → `## Aktif Kayıtlar` | Kanal bazlı onaylı kural, tercih, karar ve dersler |
| `GC-NNN` | `groups/<slug>/BRAIN.md` → `## Bekleyen Adaylar` & `## Reddedilenler` *(ortak ID uzayı)* | Kanal bazlı onay bekleyen / reddedilen adaylar |

Kimlikler yeniden kullanılmaz; silinen, reddedilen, `superseded` veya `moved` olan kayıtların ID'si boşta kabul edilmez.

### B. Yaşam Döngüsü ve Durumlar (`durum`)

- **Onaylı kayıtlar (`R-`, `P-`, `D-`, `G-`):** Yalnız `active`, `superseded`, `deprecated` veya `moved` değerlerini alabilir. `pending` ve `rejected` onaylı dosyalarda/bölümlerde yasaktır.
- **Bekleyen adaylar (`C-` in `candidates.md`, `GC-` in `## Bekleyen Adaylar`):** Yalnız `pending`.
- **Reddedilenler (`C-` in `rejected.md`, `GC-` in `## Reddedilenler`):** Yalnız `rejected`.
- Eski kaydın üzerine sessizce yazılmaz: çelişen veya güncellenen kayıt yeni ID ile eklenir (`yerine_gecer: <ESKI-ID>`), eski kayıt `durum: superseded` ve `yerine_gecen: <YENI-ID>` olarak işaretlenir. Yanlış sınıflandırılan kayıtlar `durum: moved` ve `yerine_gecen: <hedef-dosya>#<YENI-ID>` ile taşınır.

### C. Kayıt Alanları (ASCII Metadata Anahtarları)

- **Onaylı global/kanal kayıtları:**
  - Zorunlu: `durum`, `alan` *(global)* veya `tur` *(kanal: `kural|tercih|karar|ders`)*, `kural` *(veya `D-` için `karar`)*, `gerekce`, `kaynak` (`kullanici-yonergesi|retro|qa|arastirma|denetim|varlik-inceleme`), `kanit`, `aday` (`C-NNN|GC-NNN|dogrudan-onay`), `olusturma`, `onay`, `guncelleme`.
  - Opsiyonel: `yerine_gecer`, `yerine_gecen`, `istisna_ettigi` *(kanal kayıtlarında esnek global kural istisnası)*, `kapanis_gerekcesi` *(`deprecated` için)*, `etiketler`.
- **Bekleyen adaylar (`C-`, `GC-`):**
  - Zorunlu: `durum: pending`, `hedef` *(global adayda)* veya `tur` *(kanal adayında)*, `oneri`, `gerekce`, `kaynak`, `kanit`, `cakisma`, `tarih`, `etiketler`.
- **Reddedilenler (`C-`, `GC-`):**
  - Zorunlu: `durum: rejected`, `oneri`, `kanit`, `tarih`, `ret_tarihi`, `ret_gerekcesi`.

### D. İzolasyon, Onay ve Ajan Birliği İlkeleri

1. **`kanit` Alanı İstisnası:** Repo-göreli dosya yollarına (örn. `groups/<slug>/episodes/...`) yalnızca `kanit` metadata alanında izin verilir. `kanit` alanı kural metni, öneri veya genel hafıza bağlamı olarak değerlendirilmez ve oturum başı bağlam çıktısına dahil edilmez.
2. **Onay Eşiği:** Örtük sinyaller ve retrolar yalnız `pending` aday olur. Kullanıcı açıkça *"bunu kural olarak kaydet"* veya eşdeğer bir talimat verdiğinde mevcut hafızayla çakışma yoksa ikinci onay istemeden kaydedilir; belirsizlik veya çakışma varsa mutlaka kullanıcıya sorulur.
3. **Ajan Birliği:** Claude Code, Antigravity ve Codex aynı repo-içi hafıza kaynaklarını (`AGENTS.md`, `brain/`, `groups/<slug>/BRAIN.md`, `skills/brain-memory/`) kullanır; ajan özelinde zorunlu hook veya repo-dışı auto-memory bağımlılığı oluşturulmaz.
