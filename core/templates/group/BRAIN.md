# Grup İkinci Beyni — Ornek Grup

Yalnızca bu gruba özel öğrenilmiş dersler, tercihler, kurallar ve karar kayıtları (`G-NNN` / `GC-NNN`). Tüm grupları ilgilendiren genel kurallar kökteki `brain/` yapısında tutulur.

## Aktif Kayıtlar
- (Henüz onaylı kayıt yok.)

Biçim örneği (kod çiti içi ayrıştırılmaz):

```markdown
## G-001
- durum: active
- tur: ders
- kural: Yalnızca bu kanala özel örnek kural veya öğrenilmiş ders.
- gerekce: Neden bu kanala özel tutulduğu.
- kaynak: retro
- kanit: groups/ornek-grup/episodes/001-ilk/qa.md
- aday: GC-001
- istisna_ettigi: ""
- olusturma: 2026-12-07
- onay: 2026-12-07
- guncelleme: 2026-12-07
- yerine_gecer: ""
- yerine_gecen: ""
- etiketler: [ornek]
```

## Bekleyen Adaylar
- (Henüz onay bekleyen kanal adayı yok.)

```markdown
## GC-001
- durum: pending
- tur: ders
- oneri: Henüz onaylanmamış kanal özelindeki öneri.
- gerekce: Neden önerildiği.
- kaynak: qa
- kanit: groups/ornek-grup/episodes/001-ilk/qa.md
- cakisma: yok
- tarih: 2026-12-07
- etiketler: [ornek]
```

## Reddedilenler
- (Henüz reddedilen kanal adayı yok.)

```markdown
## GC-002
- durum: rejected
- tur: tercih
- oneri: Reddedilen kanal önerisi.
- gerekce: İlk öneri gerekçesi.
- kaynak: retro
- kanit: groups/ornek-grup/episodes/001-ilk/qa.md
- tarih: 2026-12-07
- ret_tarihi: 2026-12-07
- ret_gerekcesi: Kullanıcı mevcut tarzı korumayı seçti.
```
