---
name: studio-onboarding
description: Profil yoksa ilk oturumda kullanıcıyla tanışır, cevaplarla profili, ilk tercihleri ve kanalları kurar. `profile/PROFILE.md` bulunmadığında her işten önce kullanılır.
---

# studio-onboarding

*Yönetmen* çalıştırır. Tetik: `profile/PROFILE.md` yok (`studio.py status` da bunu söyler).

## 1. Kurallar

- Soruları **sırayla ve tek tek** sor; bir cevabı almadan sonrakine geçme.
- Her soru atlanabilir; bunu en başta söyle. Atlanan başlığa `atlandı` yaz.
- Varsayım yapma (`R-004`): söylenmeyen bilgiyi uydurma.
- Şifre, API anahtarı veya token isteme; hiçbir dosyaya yazma.
- Kullanıcının dilinde konuş.

## 2. Sorular

1. **Sen ve diller:** Kimsin? Seninle hangi dilde konuşayım, içerikler hangi dilde olacak? (iki ayrı cevap)
2. **Platformlar ve hesaplar:** YouTube, Instagram, TikTok, Facebook, X veya başka? Handle'lar boş kalabilir.
3. **Kanallar:** Kaç kanal ya da marka? Her birinin konusu, hedef kitlesi ve tonu ne?
4. **Görsel üretim yolu:** Kodla animasyon (Remotion 2D/3D), AI görsel, AI video ya da karma? Elindeki araçlar ve bütçe?
5. **Ses:** Seslendirme olacak mı, hangi servisle (ElevenLabs ya da yerel), yoksa sözsüz mü?
6. **Donanım:** GPU ve VRAM (render ayarı için), işletim sistemi?
7. **Yayın:** Elle mi, zamanlayıcı bir araçla mı?

## 3. Çıktılar

Yazmadan önce cevapların kısa özetini gösterip onay al.

1. `profile/PROFILE.md`: Markdown; başlıklar yukarıdaki 7 soru. Dosya git'e girmez.
2. Kullanıcının onayladığı her kalıcı tercih için (`P-NNN`):
   ```bash
   python3 core/cli/studio.py brain search "<anahtar-ifade>"
   python3 core/cli/studio.py brain approve --direct --scope global --target preferences \
     --text "<tercih>" --rationale "<gerekçe>" --evidence "tanisma"
   ```
3. Kanal klasörü: `python3 core/cli/studio.py setup [--kanallar <klasör>]`. Varsayılan `../kanallar` zaten doluysa kullanmadan önce kullanıcıya sor.
4. Her kanal için:
   ```bash
   python3 core/cli/studio.py new-group <slug> --name "<Ad>" --rota "@<handle>" \
     --lang <dil> --platforms <youtube,instagram,tiktok> --engine <motor>
   ```
   Ardından `groups/<slug>/GROUP.yaml` ve `groups/<slug>/BRAND.md` dosyalarını cevaplarla doldur (`group-setup` skill'i). `GROUP.yaml` yalnız `youtube`, `instagram`, `tiktok` platformlarını kabul eder; diğerlerini profile yaz.
5. `STATE.md`: "Kurulum tamam, sıradaki: ilk bölüm".

## Kapı Ölçütü

- [ ] 7 başlığın her biri soruldu ya da kullanıcı atladı.
- [ ] `profile/PROFILE.md` yazıldı; sır veya anahtar içermiyor.
- [ ] Yalnız onaylanan tercihler `P-NNN` olarak kaydedildi.
- [ ] Her kanal `new-group` ile açıldı, `GROUP.yaml` ve `BRAND.md` dolduruldu.
- [ ] `STATE.md` güncellendi ve `bash scripts/check.sh` geçti.
