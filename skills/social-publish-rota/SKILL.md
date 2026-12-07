---
name: social-publish-rota
description: Hazır videodan YouTube, Instagram Reels ve TikTok için platforma özel yayın metinleri üretir, rota.post/v1 paketini oluşturur ve Rota MCP üzerinden taslak/zamanlama gönderir.
---

# social-publish-rota

*Üretici* veya *Yönetmen* rolü tarafından, yalnız `video-qa` Onay 3'ü alınmış bölümler için çalıştırılır.

## 0. Başlamadan Önce Okunacaklar

- `python3 core/cli/studio.py brain context --group <slug> --stage publish` (`brain/rules/publish.md`, `brain/rules/workflow.md`, `brain/preferences.md`, yalnız bu grubun `BRAIN.md` kayıtları)

## 1. Platforma Özel İçerik Uyarlama

`groups/<slug>/GROUP.yaml` içindeki `platforms` ve `adaptation` notları ile `BRAND.md` okunur. Aynı metin 3 platforma körü körüne kopyalanmaz; yalnız `enabled: true` olan her platform için kendi ritmine ve izleyicisine uygun `episodes/<bölüm>/publish/<platform>.md` hazırlanır:

- **`publish/youtube.md`:**
  - Başlık (`≤ 55` karakter, abartısız, merak/sonuç odaklı)
  - Açıklama (ilk 2 satır kanca + `[D]` kaynak bağlantıları + varsa bölüm zaman damgaları)
  - Etiketler (virgüllü liste), gizlilik (`public`/`unlisted`), oynatma listesi, AI beyanı
  - `İlk Yorum:` satırı (varsa kanal adına sabitlenecek soru/kaynak yorumu)
- **`publish/instagram.md`:**
  - Reels caption (ilk satır kanca + kısa hikâye/soru + 3–5 hedefli hashtag)
  - Kapak uyarısı: profil ızgarasında ortalanmış güvenli kare (`1080x1080`)
- **`publish/tiktok.md`:**
  - Kısa 1–2 satır kanca caption + 3–5 hashtag
  - AI etiketi ve hesap kısıtına göre `mode: draft` / `privacy: SELF_ONLY`

## 2. `rota.post/v1` Paketi Üretme

Platform dosyaları hazırlandıktan sonra CLI ile standart Rota belgesi üretilir:

```bash
python3 core/cli/studio.py pack-rota <grup> <bölüm> --publish-at draft --media final.mp4
```

Bu komut `episodes/<bölüm>/publish/rota.yaml` dosyasını oluşturur ve doğrular.

## 3. Rota MCP ile Gönderim (Kırmızı Çizgiler)

1. Rota MCP araçlarıyla (`list_groups`, `import_media_file`, `create_draft`, `schedule_post`, `export_post`) önce hedef grup ve medya doğrulanır.
2. **Kırmızı Çizgi:** Kullanıcı açıkça tarih/saat onayı vermedikçe her gönderi **`draft`** olarak oluşturulur; asla onaysız "şimdi yayınla" yapılmaz.
3. İşlem sonunda `meta.yaml` `status` (`scheduled` veya `published`) ve `groups/<slug>/CALENDAR.md` tablosu güncellenir.

## Kapı Ölçütü

- [ ] `GROUP.yaml` içindeki her etkin platform için `publish/<platform>.md` dosyası dolu.
- [ ] `publish/rota.yaml` (`schema: rota.post/v1`) CLI ile üretildi ve `bash scripts/check.sh` geçti.
- [ ] Rota MCP'ye yalnızca taslak (`draft`) veya kullanıcı onaylı zamanlama gönderildi.
- [ ] `CALENDAR.md` ve `meta.yaml` güncellendi.
