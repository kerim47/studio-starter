# Gemini / Antigravity Giriş Köprüsü

Bu depo model-bağımsızdır. Sistemin tek gerçek kaynağı `AGENTS.md`, güncel durum `STATE.md` dosyasındadır. Her oturumda ikisini de oku.

- **İlk açılış (her şeyden önce):** `profile/PROFILE.md` yoksa başka iş yapmadan `skills/studio-onboarding/SKILL.md` dosyasını oku ve uygula.
- **Skill dizini:** `.gemini/skills/` (`skills/` klasörüne bağlı 9 yerel skill; hafıza yönetimi `brain-memory`).
- **Rol eşlemesi:** Alt görevlerde ve planlarda `AGENTS.md` §2'deki roller (*Yönetmen*, *Araştırmacı*, *Üretici*, *Denetçi*) kullanılır; mimari kurallar yalnız `AGENTS.md` içinde tutulur.
- **Oturum başı:** `python3 core/cli/studio.py status` ve `python3 core/cli/studio.py brain context [--group <slug>]` çalıştır.
- **Kanallar:** `groups` depo dışındaki `../kanallar` klasörüne linktir; git'e eklenmez.
- **Ortak hafıza:** Repo-dışı auto-memory veya ajan-özel hook kullanma; tüm kalıcı kayıtlar `brain/` ve `groups/<slug>/BRAIN.md` içinde tutulur.
- **Oturum sonu (zorunlu):** `bash scripts/check.sh` komutu hatasız geçmeden işi bitmiş sayma.
