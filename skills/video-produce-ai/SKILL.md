---
name: video-produce-ai
description: Higgsfield, Veo, Kling, Runway, Sora veya HeyGen gibi AI video araçlarıyla çalışan grupların prompt, klip üretimi, ffmpeg montaj ve güvenli alan derlemesini yürütür.
---

# video-produce-ai

*Üretici* rolünün AI video üretim aşamasıdır (`GROUP.yaml` `engine: ai-video` veya `hybrid` olan gruplar).

## 1. Sert Motor İzolasyonu

- Bu skill kullanıldığında `core/engine-remotion/` içine dokunulmaz ve `groups/` içine `package.json` veya `node_modules` eklenmez.
- Tüm sahne prompt'ları ve ham klipler yalnızca ilgili bölüm klasörü içindeki `prompts/` ve `clips/` altında tutulur.
- `core/engine-remotion/` kullanan kod-tabanlı gruplarla dosyalar veya ayarlar asla karıştırılmaz.

## 2. Başlamadan Önce Okunacaklar

1. `python3 core/cli/studio.py brain context --group <slug> --stage story` çıktısı (`brain/rules/workflow.md`, `brain/rules/story.md`, `brain/preferences.md` ve yalnız bu grubun aktif `BRAIN.md` kayıtları)
2. Grubun `groups/<slug>/GROUP.yaml` (`engine_tool`, `audience`, `deliverables`, `platforms`), `BRAND.md` ve `BRAIN.md` dosyaları
3. Bölümün onaylanmış `script.md` ve `audio/` çıktıları

## 3. İş Akışı (Kredi Korumalı)

1. **Prompt Planı (`prompts/shots.md`):**
   - Her sahne için tek stil çapası, karakter/mekân tutarlılığı, kamera hareketi, ışık, en/boy oranı (`9:16` / `16:9`) ve kullanılacak araç (`engine_tool`) yazılır.
   - İnsan yüzü, karakter, jest veya duygu içeren her prompt için global `humanize` skill'i adıyla çağrılır; kuralları buraya kopyalanmaz.
2. **Ön İzleme / Onay 2 (Toplu Üretim Öncesi):**
   - Bütün sahneler tek seferde üretilmez. Önce ilk kritik 1–2 kilit kare veya test klibi üretilip `studio.py safe-zone` ile kontrol edilir ve kullanıcı onayı (`meta.yaml` `approvals.stage2_frames`) alınır.
3. **Klip Üretimi (`clips/`):**
   - Onaylanan tarzda sahne klipleri `clips/` altına (git dışı) indirilir; tekrar kullanılacak stil referansları not edilir.
4. **Montaj ve Ses Birleştirme (`core/cli/media` + `ffmpeg`):**
   - Klipler ritme göre kesilip birleştirilir; `studio.py loudness --normalize` ile `-14 LUFS` korunur, ses miksi ve varsa altyazı eklenip `out/final.mp4` üretilir.
   - `studio.py safe-zone` ve `studio.py qa` ile teknik + görsel doğrulama yapılır.

## Kapı Ölçütü

- [ ] `core/engine-remotion/` ve diğer grupların dosyalarına dokunulmadı.
- [ ] `prompts/shots.md` içinde araç, oran ve tutarlı stil çapası tanımlı.
- [ ] Kilit sahneler için **Onay 2** toplu klip üretiminden önce alındı.
- [ ] Nihai video `out/final.mp4`, ortak `9:16` güvenli alana (`docs/PLATFORMS.md`) ve `-14 LUFS` kuralına uygun.
