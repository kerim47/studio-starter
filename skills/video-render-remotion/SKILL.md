---
name: video-render-remotion
description: Tek ortak motoru kullanarak sahne kodu yazar, kontak kare sayfasıyla görsel doğrulama yapar ve GPU/VRAM kurallarına uygun parçalı final render alır.
---

# video-render-remotion

*Üretici* rolünün görsel sahne ve render aşamasıdır.

## 0. Başlamadan Önce Okunacaklar

1. `python3 core/cli/studio.py brain context --group <slug> --stage animation` (`brain/rules/animation.md`, `brain/rules/workflow.md`, `brain/preferences.md` ve yalnız bu grubun `BRAIN.md` kayıtları)
2. Grubun `groups/<slug>/GROUP.yaml`, `BRAND.md` ve bölümün onaylı `script.md` + `audio/` çıktıları

## 1. Tek Ortak Motor ve Mimari Kuralı

- Tüm ortak Remotion/Three.js yardımcıları ve kitleri `core/engine-remotion/` altında yaşar.
- `groups/<slug>/` veya `episodes/` içine asla yeni `package.json` veya `node_modules` kurulmaz. Bölüme özgü sahne verisi yalnız `episodes/<bölüm>/scene/` içine yazılır.
- Kanala özel kompozisyon kodu `groups/<slug>/remotion/` altına yazılır ve `index.tsx` içinden `export const Compositions` ile kaydedilir; ortak paketler `@studio/packages/...` ile alınır, motorun `src/Root.tsx` dosyasına kanal eklenmez.
- HTML/HyperFrames tabanlı bir video üretiliyorsa ilgili `hyperframes` skill'i adıyla çağrılır; kuralları buraya kopyalanmaz.
- Karakter, duygu, mimik veya canlı hareket içeren her sahnede global `humanize` skill'i adıyla çağrılır; kuralları buraya kopyalanmaz.

## 2. Determinizm ve Donanım Kuralları

- **Saf Frame Fonksiyonu:** Sahne durumu yalnızca `frame` numarasından türetilir; kareler arası mutable global durum bırakılmaz (aksi halde parçalı/paralel render'da sıçrama ve siyah şerit oluşur).
- **2D Karakter Yönü:** Karakter bakış yönü (`facing`) değiştiğinde dirsek/diz bükülme işaretleri tek merkezi fonksiyonda hesaplanır.
- **Güvenli Alan (`9:16`):** Tüm kritik görseller, yıl kartları ve altyazılar `docs/PLATFORMS.md` ortak güvenli sınırları (**üst ≥ 250 px, alt ≥ 480 px, sağ ≥ 150 px, sol ≥ 60 px**) içinde tutulur.
- **VRAM ve Eşzamanlılık:** 4 GB GPU belleği varsayımıyla aynı anda yalnızca **tek** render çalıştırılır. Varsayılan eşzamanlılık `concurrency=1`dir; yalnız `concurrency=1` ile kare-kare özdeşlik doğrulanırsa artırılır.

## 3. İki Aşamalı Render ve Onay 2

1. **Aşama A — Kontak Kare Sayfası (`stills`):** Kritik çekimlerden tekil kareler ve hareketli geçişlerden ardışık şerit kareleri üret.
2. **Kullanıcı Onay 2:** Kontak sayfası gözle incelenmeden ve `meta.yaml` `approvals.stage2_frames` doldurulmadan tam render başlatılmaz.
3. **Aşama B — Parçalı Tam Render:** Kaldığı yerden devam edebilen parçalı render ile `out/master.mp4` üret, ardından ses miksiyle birleştir (`final.mp4`). `meta.yaml` `status` alanını `render` yap.

## Kapı Ölçütü

- [ ] `groups/` altında `package.json` veya `node_modules` yok; sahne kodu deterministik.
- [ ] `9:16` çıktılarda ortak güvenli alan (üst 250 / alt 480 / sağ 150 / sol 60 px) ihlali yok.
- [ ] Kontak kare sayfası incelendi ve **Onay 2** `meta.yaml` içine işlendi.
- [ ] `out/` altında final video ve kapak kareleri sorunsuz üretildi.
