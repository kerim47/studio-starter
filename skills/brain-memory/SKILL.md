---
name: brain-memory
description: Oturum başı bağlam yükleme, yeni bilgileri sınıflandırma, tekrar/çakışma denetimi, onay eşiği yönetimi, kanal değişimi izolasyonu ve oturum sonu kalıcı hafıza güncellemesini yürütür.
---

# brain-memory

Tüm roller (*Yönetmen*, *Araştırmacı*, *Üretici*, *Denetçi*) ve tüm AI araçları (Claude Code, Antigravity, Codex) için tek ortak kalıcı hafıza protokolüdür. Repo-dışı auto-memory veya ajan-özel zorunlu hook kullanılmaz.

## 1. Oturum Başlangıcı ve Kanal Değişimi

1. Oturum başında önce aktif hafıza bağlamını yükle:
   ```bash
   python3 core/cli/studio.py brain context [--group <slug>] [--stage <alan>]
   ```
   - `candidates.md`, `rejected.md`, `GC-NNN` adayları, `superseded`/`deprecated`/`moved` kayıtlar ve `kanit` alanındaki dosya yolları genel bağlama **yüklenmez**.
2. **Kanal değişimi protokolü:** Aynı oturumda farklı bir kanala geçildiğinde:
   - Eski kanalın bağlamını kapattığını açıkça belirt.
   - Yeni kanal için `studio.py brain context --group <yeni-slug>` çalıştır ve yalnız yeni kanalın `GROUP.yaml`, `BRAND.md`, `BRAIN.md` dosyalarını oku.
   - İki kanalın üslubu belirgin biçimde farklıysa önceki kanal tonunun sızmaması için yeni oturum/bağlam sıfırlaması öner.

## 2. Bilgi Sınıflandırma ve Kayıt Boru Hattı

Kullanıcının söylediği her şeyi kaydetme; yalnız kalıcı değeri olan bilgileri 6 kapıdan geçir:

1. **Gizlilik & PII Kapısı:** API anahtarı, token, parola, e-posta, telefon, IBAN, TCKN, üretici model adı veya kişisel mutlak kullanıcı dizini yolu içeren hiçbir bilgi kaydedilmez; kullanıcıya uyarı verilir.
2. **Kalıcılık Kapısı:** Geçici görev/bölüm detayları `brain/` içine yazılmaz (`STATE.md` veya `episodes/<ep>/` içinde kalır).
3. **Kapsam & Kategori Kapısı:**
   - Genel kullanıcı tercihi → `brain/preferences.md` (`P-NNN`)
   - Genel çalışma kuralı → `brain/rules/workflow.md` (`R-NNN`)
   - Alan üretim kuralı → `brain/rules/<story|audio|animation|qa|publish>.md` (`R-NNN`)
   - Proje / mimari kararı → `brain/decisions.md` (`D-NNN`)
   - Kanal-bağımsız olgu/konu araştırması → `brain/research/` (`studio.py new-research`)
   - Kanal-özel kural/tercih/karar/ders → `groups/<slug>/BRAIN.md` (`G-NNN` / `GC-NNN`)
   - *`kanit` Kuralı:* Repo-göreli dosya yollarına yalnızca `kanit` metadata alanında izin verilir.
4. **Tekrar & Çakışma Kontrolü (Zorunlu):** Kaydetmeden önce mutlaka ara:
   ```bash
   python3 core/cli/studio.py brain search "<anahtar-ifade>" [--group <slug>] [--include-inactive]
   ```
   - Reddedilenlerde (`rejected`) varsa tekrar önerme.
   - Birebir tekrar varsa yeni kayıt açma.
   - Eski bir kayıtla çelişiyorsa **asla sessizce üzerine yazma**; eski ve yeni kaydı yan yana göster.
5. **Onay Eşiği:**
   - Örtük sinyal, QA gözlemi veya retro bulgusu → yalnız `pending` aday (`studio.py brain propose --scope <global|group:slug> ...`).
   - Kullanıcı açıkça *"bunu kural olarak kaydet"* veya eşdeğer talimat verdiyse ve çakışma/belirsizlik yoksa → doğrudan onay (`studio.py brain approve --direct ...`). Çakışma veya belirsizlik varsa mutlaka kullanıcıya sor.
6. **Güncelleme, Kapatma ve Yanlış Sınıflandırma:**
   - Çelişen/güncellenen aktif kayıt: `studio.py brain supersede <ESKI-ID> ...`
   - Geçerliliği biten kayıt: `studio.py brain deprecate <ID> --reason "..."`
   - Yanlış kapsama/alana yazılan kayıt: `studio.py brain move <ESKI-ID> --to <hedef>`

## 3. Oturum Sonu İş Akışı

1. Oturumda ortaya çıkan kalıcı tercih, karar, kural veya ders adaylarını `brain pending` ve `brain search` ile kontrol et.
2. Bekleyen önerileri oturum sonunda tek kısa özet kartıyla kullanıcı onayına sun (`approve` / `reject` / `propose`).
3. Son kontrol: `bash scripts/check.sh` 0 hata ile geçmeden oturumu kapatma.

## Kapı Ölçütü

- [ ] Onaysız hiçbir aday `brain/rules/`, `preferences.md`, `decisions.md` veya `G-NNN` altına yazılmadı.
- [ ] Kayıt öncesi `brain search` ile tekrar, ret ve çakışma kontrolü yapıldı.
- [ ] Hiçbir mevcut kayıt sessizce silinmedi veya üzerine yazılmadı (`supersede` / `deprecate` / `move` kullanıldı).
- [ ] `bash scripts/check.sh` komutu 0 hatayla geçti.
