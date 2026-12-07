---
name: video-brief-story
description: Grup kimliğine uygun konu araştırır, kaynak doğrular, senaryo ve çekim listesi (shotlist) üretir. Yeni bölüm başlatılırken veya hikâye/araştırma aşamasında kullanılır.
---

# video-brief-story

*Yönetmen* veya *Araştırmacı* / *Üretici* rollerinin ilk adımıdır. Ses ve sahne koduna geçmeden önce doğrulanmış hikâye ve çekim planını çıkarır.

## 1. Başlamadan Önce Okunacaklar

1. `python3 core/cli/studio.py brain context --group <slug> --stage story` çıktısı (`brain/rules/workflow.md` `R-004`/`R-006`, `brain/rules/story.md` `R-002`/`R-003`, `brain/preferences.md`, `brain/decisions.md` ve yalnız bu grubun aktif `BRAIN.md` kayıtları)
2. `brain/research/` (mevcut kanal-bağımsız ortak araştırma var mı kontrol et)
3. Hedef grubun `groups/<slug>/GROUP.yaml` (`audience`, `deliverables`, `formats`, `rights`, `platforms`), `BRAND.md`, `BRAIN.md`, `CALENDAR.md` dosyaları
3. Bölüm henüz açılmadıysa önce CLI ile aç:
   ```bash
   python3 core/cli/studio.py new-episode <grup> <slug> --title "<Başlık>"
   ```

## 2. Araştırma, Varsayım Yasağı ve Doğruluk Kuralları

- **Ortak Araştırma Havuzu (`brain/research/`):** Önce `brain/research/` içinde konuyla ilgili mevcut bir araştırma olup olmadığına bak; yeni genel araştırmayı `python3 core/cli/studio.py new-research <slug> --topic "..."` ile havuza kaydet (kanal kimliği/hitabı karıştırmadan).
- **Varsayım Yasağı (`R-004`):** Hedef kitle, görsel stil, ses/telif kaynağı veya içerik formatı net değilse varsayımla ilerleme; seçenekleri gerekçeleriyle kullanıcıya sor.
- Her olgu/rakam iddiası ya açılıp okunan birincil/güvenilir bir kaynağa (`[D: kaynak-id]`) ya da açık varsayım etiketine (`[V]`) dayanır.
- Kamu malı eserlerde bile çeviri, uyarlama ve ses kaydı hakları ayrıca kontrol edilip `Kaynak:` notuna yazılır.
- YouTube videosu, veri veya thumbnail indirilmez; rakip/örnek incelemesi yalnızca bağlantı + gözlemle yapılır.
- Hassas veya tarihî konularda (çatışma, şiddet, otoriter semboller) YouTube **EDSA eğitim bağlamı** yalnızca başlık/açıklamada değil, doğrudan videonun **görüntü veya sesinde** planlanır.

## 3. Senaryo ve Çekim Planı (`script.md` + `meta.yaml`)

- **4 Katmanlı İnsancıl Anlatım (`R-002` + `R-003`):**
  1. *Sade Gerçek:* Karmaşık bilgiyi sade, anlaşılır ve doğrulanmış bir çekirdeğe indir.
  2. *İnsan Gözlemi / Deneyimi:* İzleyicinin kendi hayatından veya gözleminden tanıyacağı somut bir duygu/olay kur.
  3. *Mizah veya Düşündüren Kırılma:* Grubun `audience.humor_level` ayarına göre ince mizah ya da zihni durduran bir tezat ekle; kuru ansiklopedi dilini, clickbait'i ve yapmacık etkileşimi reddet.
  4. *Doğal Yorum & Abone Kancası:* "Abone ol" diye yalvarmadan tartışma/hatırlama tetikleyen bir soru ve sonraki bölümü merak ettiren bir kapanış bırak.
- **Yerel Hitap ve Üslup:** Yazmadan önce `GROUP.yaml` içindeki `audience` (`locale`, `addressing`, `tone`, `narrative_style`) alanlarını oku; her kanal kendi kitlesinin diliyle konuşsun.
- **Esnek Süre & Format:** `GROUP.yaml` içindeki `formats`, `deliverables`, `flexible_duration` ve `BRAND.md` rehberine göre süre belirlenir:
  - Dikey (`9:16`) kısa video: Kanalın formatına göre değişir (ör. şiir/dize için ~15–30 sn, hikâye/anlatı için ~45–85 sn; `flexible_duration: true` ise konuya göre farklı süre de önerilebilir).
  - Yatay (`16:9`) uzun video: bölüm/perde yapısı, görsel tempo değişimleri, gerekiyorsa içinden dikey kesit adayları işaretlenir.
- **TTS ve Kaynak Ayrımı:** Seslendirilecek satırlar ile `Kaynak:` notları kesin olarak ayrılır. Yıllar ve sayılar ekran metninde rakamla, TTS metninde okunuş notuyla verilir.
- **Süre Bütçesi:** Konuşma süresine çekim başına nefes/geçiş payı (~0.9 sn) eklenerek hesaplanır.
- Çok çekimli sahnelerde ana motifin durumu (örneğin ışık, nesne sayısı) her çekimin başında belirtilir.
- `meta.yaml` içindeki `status` alanı `script` olarak güncellenir.

## 4. Kullanıcı Onay 1

Sunulacak özet:
1. Konu ve tek cümlelik kanca
2. Temel kaynaklar (`[D]` listesi) ve varsa EDSA/politika notu
3. Tam senaryo + tahmini süre + hedef platformlar (YT / IG / TikTok)

Kullanıcı açıkça onaylayıp `meta.yaml` `approvals.stage1_story` tarihini işlemeden ses veya render aşamasına geçilmez.

## Kapı Ölçütü

- [ ] Bölüm klasörü `studio.py new-episode` ile açıldı; `meta.yaml` geçerli.
- [ ] Tüm olgusal iddialar `[D: ...]` veya `[V]` etiketli; kaynaklar `Kaynak:` satırında ayrı.
- [ ] Kuru ansiklopedi dili yok; metin grubun `audience` hitabına, mizah dozuna ve doğal etkileşim kancasına uygun.
- [ ] `GROUP.yaml` içindeki tüm hedef platform süre sınırları korunuyor.
- [ ] Kullanıcı **Onay 1** alındı ve `meta.yaml` `approvals.stage1_story` alanına kaydedildi.
