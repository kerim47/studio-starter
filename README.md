# İçerik Stüdyosu (starter)

## Ne bu

YouTube, Instagram Reels ve TikTok için kendi kanallarını yönettiğin, **model-bağımsız** bir video üretim ve yayın stüdyosu. Hangi yapay zekâ ajanını kullanırsan kullan tek kaynak `AGENTS.md` dosyasıdır. Depo boş gelir: kanal, tercih ve karar kayıtlarını ilk açılışta senin cevapların oluşturur.

## Gereksinimler

- Python 3.12 (ek paket gerekmez)
- Node 20+
- ffmpeg ve ffprobe
- GPU isteğe bağlıdır; yoksa render CPU ile daha yavaş yapılır.
- Linux veya macOS. **Windows'ta WSL2 içinde kullan:** depo sembolik linklere (skill linkleri, `groups` kanal linki) ve bash betiklerine (`scripts/check.sh`) dayanır, doğrudan Windows'ta çalışmaz. PowerShell'de (yönetici) `wsl --install`, ardından Ubuntu terminalinde araçları kur ve depoyu WSL'in kendi diskine (`~/...`) klonla; `/mnt/c/...` altında linkler ve dosya izleme sorun çıkarır.

## İlk kurulum

1. Render motorunun bağımlılıklarını kur:
   ```bash
   cd core/engine-remotion && npm ci && cd ../..
   ```
2. İstersen skill'leri global ajan klasörlerine bağla (`--dry-run` ile önce bakabilirsin):
   ```bash
   bash scripts/install-skills.sh
   ```
3. Bu klasörde yapay zekâ ajanını aç ve **"merhaba"** yaz. Ajan seninle tanışır, `profile/PROFILE.md` dosyanı yazar ve ilk kanalını kurar. Her soruyu atlayabilirsin.

Her şeyin yerinde olduğunu doğrulamak için: `bash scripts/check.sh`

## Klasörler

- `AGENTS.md`: sistem haritası ve değişmez kurallar
- `STATE.md`: güncel durum ve sıradaki adımlar
- `skills/`: iş akışı skill'leri (`studio-onboarding` ilk tanışmadır)
- `brain/`: kalıcı hafıza (kurallar, tercihler, kararlar, araştırma)
- `profile/`: sana ait profil; git'e girmez
- `groups/`: kanal klasörüne kısayol (`studio.py setup` kurar); git'e girmez
- `core/`: CLI, render motoru ve şablonlar
- `docs/`: mimari ve platform sınırları

## Komutlar

```bash
python3 core/cli/studio.py status
python3 core/cli/studio.py setup [--kanallar <klasör>]
python3 core/cli/studio.py new-group <slug> --name "Kanal Adı" --rota "@handle"
python3 core/cli/studio.py new-episode <slug> <bolum-slug> --title "Başlık"
python3 core/cli/studio.py brain context [--group <slug>]
bash scripts/check.sh
```

Yayın zamanlayıcı entegrasyonu isteğe bağlıdır; videoları elle de yükleyebilirsin.
