---
name: group-setup
description: Yeni marka grubu açar; GROUP.yaml, BRAND.md, çoklu platform (YT/IG/TikTok) hesap planı ve marka görsel prompt'larını standart şablondan kurar.
---

# group-setup

Yeni bir kanal/marka ailesi eklendiğinde *Yönetmen* tarafından çalıştırılır.

## 1. Mevcut Varlık İnceleme ve Varsayım Yasağı (`R-004` + `R-006`)

- Eğer kullanıcının daha önceden ürettiği görsel, video, ses veya format notu varsa önce bunları incele; mevcut kimliği anlamadan yeni kimlik uydurma.
- Hedef kitle, görsel stil, ses/telif kaynağı veya içerik formatı net değilse kullanıcıya gerekçeli seçenekler sun ve onay al.
- Mevcut diğer grupların dosyalarına ve `core/` motoruna dokunma.

## 2. Standart Grup İskeleti Oluşturma

Elle klasör açılmaz; her yeni marka CLI üzerinden oluşturulur:

```bash
python3 core/cli/studio.py new-group <grup-slug> \
  --name "<Marka Adı>" \
  --rota "@<handle>" \
  --lang tr \
  --platforms youtube,instagram,tiktok
```

Şablon `core/templates/group/` altındadır; yeni grup depo dışındaki kanal klasörüne `groups` linki üzerinden yazılır.

## 2. Marka ve Platform Yapılandırması

1. `groups/<grup-slug>/GROUP.yaml`:
   - `youtube.format` (`long`, `shorts`, `both`), `playlist`, `ai_disclosure`
   - `instagram.format` (`reels`), `max_sec`
   - `tiktok.mode` (`draft` / `direct`), `privacy` (`SELF_ONLY` / `PUBLIC_TO_EVERYONE`)
   - `voice` (`provider`, `voice_id`, `target_lufs: -14`)
2. `groups/<grup-slug>/BRAND.md`:
   - Tek cümlelik vaat, hedef kitle, hikâye kalıbı, renk paleti + tipografi, ses tonu, kırmızı çizgiler (yasaklar).
3. `groups/<grup-slug>/brand/`:
   - Profil görseli (`800x800`), YouTube banner (`2560x1440`, merkez güvenli alan `1546x423`), video filigranı (`150x150` şeffaf PNG) için görsel üretim prompt'ları ve platform biyografi/açıklama metinleri (`kurulum-metinleri.md`) hazırlanır.
4. `groups/<grup-slug>/CALENDAR.md`:
   - İlk 5–7 pilot konu havuzu yazılır.

## 3. Rota Studio Eşlemesi

- Rota MCP (`list_groups` / `create_group`) ile `rota_group` adının Rota Studio'da karşılığı olduğu ve ilgili YouTube/Instagram/TikTok hesaplarının gruba bağlandığı kontrol edilir.

## Kapı Ölçütü

- [ ] Grup `studio.py new-group` ile oluşturuldu; `GROUP.yaml` ve `BRAND.md` eksiksiz dolduruldu.
- [ ] `groups/<grup-slug>/` içinde `package.json` veya motor kopyası yok.
- [ ] `brand/` altında kurulum metinleri ve güvenli alanlı görsel prompt'ları hazır.
- [ ] `bash scripts/check.sh` komutu 0 hatayla geçti.
