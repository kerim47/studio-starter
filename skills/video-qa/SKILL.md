---
name: video-qa
description: Üretilen video üzerinde teknik doğrulama (ffmpeg, LUFS, A/V sync, kare farkı, döngü SSIM), görsel/platform güvenli alan denetimi ve kısa retro yürütür.
---

# video-qa

*Denetçi* rolü tarafından yürütülür. İdeal olarak sahne kodunu yazan oturumdan bağımsız ikinci gözle denetim yapılır.

## 1. Başlamadan Önce Okunacaklar

1. `python3 core/cli/studio.py brain context --group <slug> --stage qa` (`brain/rules/qa.md`, `brain/rules/workflow.md`, `brain/preferences.md`, yalnız bu grubun `BRAIN.md` kayıtları) ve `docs/PLATFORMS.md`
2. Grubun `BRAND.md` ve `BRAIN.md` dosyaları
3. Bölümün `meta.yaml`, `script.md` ve `out/` çıktıları

## 2. Teknik QA Kontrol Listesi

`episodes/<bölüm>/qa.md` dosyasına gerçek ölçüm sonuçları yazılır:
1. **Tam Akış Çözme:** `ffmpeg -v error -i out/final.mp4 -f null -` çıktısı **0 hata**.
2. **Codec & Format:** H.264 8-bit `yuv420p`, `30 fps`, AAC ses, hedef çözünürlük (`1080x1920` veya `1920x1080`).
3. **Ses Seviyesi:** `-14 LUFS` (±1 LU), gerçek tepe `≤ -1.5 dBTP`, `LRA ≤ 11`.
4. **A/V Senkron:** Ses-video kayması `≤ 40 ms`.
5. **Kare Kararlılığı:** Tek karelik siyah şerit, titreme veya beklenmeyen kare sıçraması = `0`.
6. **Döngü Dikişi (Varsa):** Son kare ile ilk kare arasında görsel süreklilik (`SSIM ≥ 0.90` veya `PSNR ≥ 35 dB`) ve ses dikişinde çıtırtısız geçiş.
7. **Altyazı:** SRT blokları zaman sıralı ve konuşma ile senkron.

## 3. Görsel, Platform ve 5 Boyutlu Kalite/Telif Denetimi (`R-005`)

- Kontak sayfası ve kritik an kareleri gözle kontrol edilir: karakter duvardan geçmiyor, eşya havada/yerde batmıyor, bakış yönü doğru.
- `9:16` videolarda hiçbir altyazı/etiket `docs/PLATFORMS.md` ortak güvenli alanını (üst 250 / alt 480 / sağ 150 px) ihlal etmiyor; kelimeler arası boşluklar temiz.
- **5 Boyutlu İçerik Değerlendirmesi (`R-005`):** `qa.md` içine şu 5 başlık için açık değerlendirme yazılır:
  1. *Doğruluk:* Olgular `[D]` kaynaklı mı, alıntılar doğru mu?
  2. *Özgünlük:* Başka kanalın kopyası olmayan özgün görsel/anlatım var mı?
  3. *Doğallık:* Yapay/robotik kalıp, clickbait veya yapmacık etkileşimden arınmış mı?
  4. *Anlatım Kalitesi:* Grubun `audience` tonuyla tutarlı, merakı ve izlenme süresini koruyor mu?
  5. *Telif & Haklar:* Ana eser (kamu malı olsa bile), çeviri, uyarlama ve ses kaydı hakları ayrı ayrı kontrol edildi mi? AI beyanı ve EDSA bağlamı tamam mı?

## 4. Kullanıcı Onay 3 ve Hızlı Retro

- Kullanıcıya tek net özet sunulur (geçti/kaldı, açık notlar). Onay alınınca `meta.yaml` `approvals.stage3_qa` doldurulur ve `status: ready` yapılır.
- **Retro kuralı:** Onaysız hiçbir kural kalıcı olmaz. Aynı sorun 2 farklı bölümde tekrar ettiyse veya kullanıcı "kural olsun" dediyse `brain-memory` skill'iyle `studio.py brain search` + `studio.py brain propose --scope <global|group:slug>` çalıştırılır (global adaylar `brain/candidates.md`, kanal adayları `groups/<slug>/BRAIN.md` `GC-NNN` altına yazılır).

## Kapı Ölçütü

- [ ] `qa.md` tüm teknik ölçümlerle dolduruldu; kritik hata yok.
- [ ] Güvenli alan, kelime boşlukları ve `R-005` 5 boyutlu kalite/telif kontrolleri geçti.
- [ ] Kullanıcı **Onay 3** alındı; `meta.yaml` `status: ready` ve `approvals.stage3_qa` güncellendi.
- [ ] Varsayılan repo kontrolü (`bash scripts/check.sh`) hatasız geçti.
