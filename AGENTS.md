# Media Studio — Ana Sistem Haritası

Bu depo; birden fazla marka grubunu (YouTube Long/Shorts, Instagram Reels, TikTok) **model-bağımsız** olarak yöneten, kod-tabanlı video üretim ve çoklu platform yayın stüdyosudur. Hangi yapay zekâ aracı veya model kullanılırsa kullanılsın tek gerçek kaynak bu dosyadır.

## 0. İlk Açılış

`profile/PROFILE.md` yoksa başka iş yapmadan `studio-onboarding` skill'ini (`skills/studio-onboarding/SKILL.md`) çalıştır. Kullanıcı yalnız selam verse bile ilk tanışma sorusunu sor; iş önerme, var olmayan kanallardan söz etme.

## 1. Başlangıç Protokolü

Her oturumun ilk adımları:
1. `STATE.md` dosyasını, `python3 core/cli/studio.py status` çıktısını ve `python3 core/cli/studio.py brain context` (çalışılacak grup varsa `--group <slug>`) çıktısını oku.
2. Çalışılacak grup varsa `groups/<slug>/GROUP.yaml`, `groups/<slug>/BRAND.md` ve `groups/<slug>/BRAIN.md` dosyalarını oku; başka grupların dosyalarını bağlama alma.
3. Aynı oturumda kanal değiştirilirse eski kanal bağlamının kapandığını belirt, yeni kanal için `studio.py brain context --group <yeni-slug>` çalıştır; üslubu zıt kanallarda yeni oturum/bağlam temizliği öner.

## 2. Roller (Model-Bağımsız)

Ajanlara görev verilirken üretici veya model adı yazılmaz; yalnızca aşağıdaki roller atanır:

| Rol | Sorumluluk |
|---|---|
| **Yönetmen** | Planlama, iş bölümü, kalite kapıları, kullanıcı onay noktaları, `STATE.md` güncellemesi |
| **Araştırmacı** | Konu/olgu doğrulama (`[D]`/`[V]`), kaynak tarama, platform/rakip gözlemi |
| **Üretici** | Brief, senaryo, shotlist, ses işleme, sahne kodu, render, yayın paketi |
| **Denetçi** | Bağımsız ikinci göz: teknik + görsel QA, güvenli alan ve politika denetimi |

## 3. Dizin Haritası ve Sorumluluk Sınırları

| Yol | Amaç | Ne Konur / Ne Konmaz |
|---|---|---|
| `AGENTS.md`, `STATE.md` | Sistem haritası ve kısa anlık durum | Kök dizine rastgele `.md`, rapor veya not bırakılmaz |
| `CLAUDE.md`, `GEMINI.md` | İnce giriş köprüleri (≤ 30 satır) | Mimari burada tekrar edilmez |
| `skills/` | 9 modüler iş akışı skill'i | `.claude/skills`, `.agents/skills`, `.gemini/skills`, `.codex/skills` buraya bağlıdır |
| `brain/` | Ortak İkinci Beyin (`rules/workflow.md`, `rules/*.md`, `decisions.md`, `research/`, `preferences.md`, `candidates.md`, `rejected.md`) | Yalnız kanal-bağımsız kurallar/kararlar/araştırma konur; kanal üslubu buraya yazılmaz |
| `core/cli/` | Stdlib CLI, YAML aracı, anti-drift doğrulayıcı | Sıfır harici bağımlılık |
| `core/engine-remotion/` | Tüm gruplar için tek ortak Remotion + Three.js motoru | Grup klasörlerine `package.json` veya `node_modules` konmaz |
| `groups/<slug>/` | Marka bazlı gruplar (`GROUP.yaml`, `BRAND.md`, `BRAIN.md`, `episodes/`, `remotion/`) | Yalnızca `studio.py new-group` ile açılır; depo dışındadır, git'e girmez |
| `core/templates/group/` | Yeni grup şablonu | Kanal içeriği konmaz |
| `docs/` | Mimari sözleşmeler, platform limitleri ve `log/YYYY-MM.md` arşivi | Eski `STATE.md` kayıtları buraya taşınır |
| `sandbox/`, `archive/` | Deneyler ve eski yedekler | Üretim motoru ve git takibini kirletmez |

**Kanal içerikleri depo dışındadır:** `groups` → `../kanallar` sembolik linki (ilk kurulum: `studio.py setup [--kanallar <klasör>]`; `status` bağlantı yoksa uyarır). Kanala özel Remotion kodu `groups/<slug>/remotion/index.tsx` içinde `export const Compositions` verir, ortak paketleri `@studio/packages/...` ile alır; motora kanal adı yazılmaz.

## 4. Çoklu Motor Yönlendirmesi ve İzolasyon

Her grup `GROUP.yaml` içindeki `engine` alanıyla kendi üretim hattını seçer; farklı motorlar aynı bölümde birbirine karıştırılmaz:

| `engine` değeri | Sorumlu Skill | Üretim Alanı |
|---|---|---|
| `remotion-threejs`, `remotion-2d` | `video-render-remotion` | `core/engine-remotion/` + bölüm `scene/` |
| `ai-video`, `hybrid` *(Higgsfield, Veo, Kling vb.)* | `video-produce-ai` | Bölüm içi `prompts/` + `clips/` + `ffmpeg` |
| `hyperframes` | Harici `hyperframes` skill'i | Bölüm içi `scene/` |
| `ffmpeg-cut` | `core/cli/media/` + `ffmpeg` | Bölüm içi `audio/` + `out/` |

## 5. Gruplar ve Çoklu Platform Modeli

Her marka **1 Grup**tur (`groups/<slug>/GROUP.yaml`) ve Rota Studio tarafındaki Grup kavramıyla 1:1 eşleşir:
- Her grupta `youtube` (`long`, `shorts`, `both`), `instagram` (`reels`) ve `tiktok` (`video`) platformları bağımsız açılıp kapatılabilir.
- Tek dikey (`9:16`) ana video üretildiğinde ortak güvenli alan kuralına uyulur (`docs/PLATFORMS.md`): **üst 250 px, alt 480 px, sağ 150 px, sol 60 px** içine kritik metin/altyazı taşırılmaz.
- Yayın çıktısı olarak `publish/rota.yaml` (`schema: rota.post/v1`) ve platforma özel metinler (`youtube.md`, `instagram.md`, `tiktok.md`) üretilir; dağıtım Rota MCP üzerinden yapılır.

## 6. Üretim → Yayın Hattı ve Onay Kapıları

```text
Fikir / Brief → Senaryo & Shotlist → [Onay 1]
  → Ses & Hizalama → Sahne Kodu & Kontak Kare → [Onay 2]
  → Tam Render → Teknik & Görsel QA → [Onay 3]
  → Çoklu Platform Paketi (rota.post/v1) → Rota MCP (taslak/takvim) → Retro
```

- **Onay 1 (Üretim öncesi):** Kaynaklı senaryo + süre bütçesi + hedef platformlar.
- **Onay 2 (Tam render öncesi):** Kontak kare sayfası + hareket şeritleri + ses senkronu onayı.
- **Onay 3 (Dağıtım öncesi):** QA raporu (`ffmpeg`, LUFS, A/V sync, kare farkı, güvenli alan) onayı.

## 7. Değişmez Kurallar (Kırmızı Çizgiler)

1. Yeni grup ve yeni bölüm **yalnızca** `python3 core/cli/studio.py new-group` ve `new-episode` ile açılır.
2. Kök dizine yeni rastgele dosya veya geçici klasör açılmaz.
3. `STATE.md` **en fazla 80 satır** tutulur; eski kayıtlar `python3 core/cli/studio.py archive-state` ile `docs/log/`'a taşınır.
4. `groups/` altına `package.json`, `node_modules` veya ayrı render motoru kurulmaz; tüm ortak motor `core/` altındadır.
5. `CLAUDE.md` ve `GEMINI.md` ince köprü olarak kalır (≤ 30 satır).
6. Onaysız hiçbir kural `brain/rules/`, `brain/preferences.md`, `brain/decisions.md` veya `G-NNN` altına yazılmaz; global adaylar `brain/candidates.md` (`C-NNN`), kanal adayları `groups/<slug>/BRAIN.md` (`GC-NNN`) içinde bekler. Mevcut kayıtların üzerine sessizce yazılmaz veya silinmez (`supersede`/`deprecate`/`move` kullanılır).
7. Tüm AI araçları (Claude Code, Antigravity, Codex) aynı repo-içi hafızayı kullanır; ajan özelinde zorunlu hook veya repo-dışı auto-memory bağımlılığı oluşturulmaz. `kanit` alanı yalnızca metadata izidir, genel hafıza bağlamına yüklenmez.
8. Varsayım yapılmaz (`R-004`): mevcut dosyalar/görseller incelenmeden kimlik uydurulmaz; eksik karar kullanıcıya gerekçeli seçeneklerle sorulur.
9. Kanal izolasyonu (`R-006`): hiçbir grup başka bir grubun klasörüne bağımlılık kurmaz; ortak beyin yalnızca kanal-bağımsız kuralları ve `brain/research/` havuzunu tutar.
10. Yayın öncesi her içerik 5 boyutta (`R-005`: doğruluk, özgünlük, doğallık, anlatım kalitesi, telif/çeviri/uyarlama/ses hakları) denetlenir; onaysız "şimdi yayınla" yapılmaz.
11. Ücretli üretilen ses dosyaları (`audio/`) silinmez; mevcut dosya varken TTS yeniden çağrılmaz.
12. Kişisel belge, `.env`, API anahtarı, PII veya şifreli sır (`enc:v1:`, token) repoya ve hafızaya konmaz.
13. Her oturum veya değişiklik sonunda **`bash scripts/check.sh`** çalıştırılır; doğrulamadan geçen iş tamamlanmış sayılır.
