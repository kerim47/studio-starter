---
name: video-audio
description: Senaryodan ücretli veya yerel seslendirme üretir, nefes kırpar, kelime hizalama (alignment), -14 LUFS miks ve SRT altyazı dosyalarını hazırlar.
---

# video-audio

*Üretici* rolünün seslendirme ve senkron aşamasıdır. Ses dosyaları hazır ve ölçülmüş olmadan sahne koduna veya render'a geçilmez.

## 1. Başlamadan Önce Okunacaklar

1. `python3 core/cli/studio.py brain context --group <slug> --stage audio` (`brain/rules/audio.md` `R-001`, `brain/rules/workflow.md`, `brain/preferences.md`, yalnız bu grubun `BRAIN.md` kayıtları)
2. Grubun `groups/<slug>/GROUP.yaml` (`voice` bölümü) ve bölümün `script.md` dosyası

## 2. Kırmızı Çizgiler (Ücretli API & Gizlilik)

- **Asla yeniden üretme:** `episodes/<bölüm>/audio/` altında zaten var olan ham ses veya hizalama önbelleği (`*.wav`, `*.mp3`, `hizalama.json`) silinmez ve üstüne yeniden ücretli API çağrısı yapılmaz. Değişiklik gerekirse yalnız değişen cümle/bölüm yeniden üretilir.
- **Klon ses kuralı:** Klon ses olarak yalnızca kullanıcının kendi onaylı sesi kullanılır; ham ses örnekleri repoya değil git dışı özel klasöre konur.
- Ham Whisper zamanlamasına tek başına güvenilmez (duraklamalarda erken yanma riski); forced alignment veya çapa tabanlı doğrulama kullanılır.

## 3. İş Akışı

1. **Seslendirme / Kayıt:** Bölüm veya cümle bazlı ham sesleri `audio/raw/` içine al; ton ve hız tutarlılığını koru.
2. **Nefes & Sessizlik Kırpma:** Cümle arası gereksiz nefesleri 10 ms çapraz geçişle (crossfade) kırp; ses kesilmeden akıcı tempo kur.
3. **Kelime Hizalama (`zaman.json` + `subs.srt`):** Kelime başlangıç/bitiş zamanlarını çıkar; altyazı bloklarının sesten önce yanmadığını kontrol et.
4. **Ortam / Müzik Miksi (`mix.wav`):** Arka plan müziği veya ortam sesini konuşma altında ducking ile dengele; çıktıyı `-14 LUFS` (±1 LU) ve en fazla `-1.5 dBTP` gerçek tepeye normalize et.
5. **Süre Kontrolü:** Gerçek ses süresi Onay 1 tahmininden %10'dan fazla saparsa sahneye geçmeden kullanıcıyı bilgilendir.
6. `meta.yaml` içindeki `status` alanını `audio` olarak güncelle.

## Kapı Ölçütü

- [ ] `audio/` altında nihai miks (`mix.wav`) ve kelime zamanları (`zaman.json`, `subs.srt`) mevcut.
- [ ] Ölçülen ses seviyesi `-14 LUFS` (±1 LU), gerçek tepe `≤ -1.5 dBTP`.
- [ ] Altyazı blokları sıralı ve konuşmadan önce yanmıyor.
- [ ] Mevcut ücretli önbellek dosyaları korundu; `meta.yaml` güncellendi.
