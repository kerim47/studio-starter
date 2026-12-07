# Platform Teknik Limitleri ve Ortak Güvenli Alanlar

Bu belge; YouTube (Long + Shorts), Instagram Reels ve TikTok için teknik video, kapak, metin ve politika kurallarını tek yerde toplar.

## 1. Video Teknik Karşılaştırma

| Özellik | YouTube Long | YouTube Shorts | Instagram Reels | TikTok |
|---|---|---|---|---|
| En/Boy Oranı | `16:9` | `9:16` | `9:16` | `9:16` |
| Çözünürlük | `1920x1080` | `1080x1920` | `1080x1920` | `1080x1920` |
| FPS / Codec | `30 fps`, H.264 8-bit 4:2:0, AAC | `30 fps`, H.264 8-bit 4:2:0, AAC | `30 fps`, H.264 8-bit 4:2:0, AAC | `30 fps`, H.264 8-bit 4:2:0, AAC |
| İdeal Süre | 6–10 dk | 55–85 sn (üst limit 180 sn) | 45–90 sn | 45–90 sn |
| Ses Seviyesi | `-14 LUFS`, max `-1.5 dBTP` | `-14 LUFS`, max `-1.5 dBTP` | `-14 LUFS`, max `-1.5 dBTP` | `-14 LUFS`, max `-1.5 dBTP` |

## 2. Dikey (`9:16`) Ortak Güvenli Alan (1080x1920)

Tek dikey master video 3 platformda da paylaşılacaksa, arayüz butonları ve açıklamaların üstüne binmemek için **en dar kesişim** kullanılır:

| Kenar | YouTube Shorts | Instagram Reels | TikTok | **Ortak Güvenli Sınır** |
|---|---|---|---|---|
| Üstten boşluk | 250 px | 220 px | 180 px | **≥ 250 px** |
| Alttan boşluk | 450 px | 420 px | 480 px | **≥ 480 px** |
| Sağdan boşluk | 140 px | 140 px | 150 px | **≥ 150 px** |
| Soldan boşluk | 60 px | 60 px | 60 px | **≥ 60 px** |

- Altyazı, yıl/tarih kartı, başlık ve ana karakter odak noktası mutlaka `[x: 60..930, y: 250..1440]` penceresi içinde kalmalıdır.
- YouTube Shorts + Reels + TikTok'ta ilk kare (`frame 0`) boş/siyah olamaz; döngülü videolarda son kare ile ilk kare arasında görsel dikiş (`SSIM ≥ 0.90`) sağlanır.

## 3. Platforma Özel Metadata ve Politika Kuralları

### YouTube (Long & Shorts)
- **Başlık:** ≤ 55 karakter (mobilde kesilmez); Shorts'ta tık tuzağı yerine merak/sonuç odaklı.
- **Açıklama:** İlk 2 satırda kanca, ardından kullanılan kaynak bağlantıları (`[D]`) ve varsa bölüm zaman damgaları.
- **İlk Yorum:** `first_comment` alanı ile kanal adına kaynak/soru/ilgili uzun video linki eklenir.
- **Kapak:** Long için `1280x720` özel kapak; Shorts için ilk kare veya `cover-yt.jpg`.
- **Politika:** AI içerik beyanı (`ai_disclosure: true`) işaretlenir; hassas tarihî konularda **EDSA eğitim bağlamı** videonun görüntüsünde veya sesinde açıkça yer alır.

### Instagram Reels
- **Caption:** Kanca ilk satır + kısa hikâye/soru + 3–5 hedefli hashtag.
- **Kapak:** Profil 3:4 / 1:1 ızgara görünümünde kırpılmaması için kapak yazısı **merkez kare (`1080x1080`)** içinde tutulur.

### TikTok
- **Caption:** 1–2 satır kısa kanca + 3–5 hashtag (uzun açıklama okunmaz).
- **AI Etiketi:** Sentetik görsel/ses içeriyorsa `ai_disclosure: true` belirtilir.
- **Denetim Kısıtı:** Denetimsiz/geliştirici modundaki TikTok uygulamalarında yayın `SELF_ONLY` veya `draft` (inbox) modunda gönderilir; kullanıcı TikTok uygulamasından kontrol edip yayınlar.
