# Kurallar: story

Onaylı hikâye ve araştırma kuralları. Yeni onaylı kurallar `brain/candidates.md` üzerinden eklenir.

Biçim örneği (kod çiti içi ayrıştırılmaz):

```markdown
## R-099
- kural: Örnek kural metni.
- kanıt: groups/ornek/episodes/001-ilk/qa.md
- aday: C-001
- onay: 2026-12-06
```

## R-002
- durum: active
- alan: story
- kural: Kuru bilgi yasaktır. Araştırma sade, net ve doğrulanmış olguya (`[D]`) dayanır; ancak metin asla ansiklopedi veya bilgi kartı gibi yazılmaz. Her senaryo konuyu insan deneyimi ve gündelik gözlemle bağlar; grubun `audience.humor_level` ayarına uygun dozda ince mizah veya düşündüren bir kırılma taşır; clickbait, sahte bilgi ve yapmacık etkileşim olmadan doğal yorum tetikleyici bir soru/ikilem ve izleyiciye sonraki bölümü bekleme nedeni veren bir kapanış kurar.
- kaynak: kullanici-yonergesi
- kanit: studio-varsayilan
- aday: doğrudan-onay
- onay: 2026-12-06
- guncelleme: 2026-12-07
- yerine_gecer: ""
- yerine_gecen: ""
- etiketler: [senaryo, hikaye, dogallik]

## R-003
- durum: active
- alan: story
- kural: Her grup kendi coğrafyasının, dilinin ve kitlesinin doğal üslubuyla konuşur; tek tip yapay zekâ dili yasaktır. Hitap biçimi (ör. samimi "arkadaşlar", sakin "sen", zarif şiirsel üslup, kuru mizah) ve mizah dozu grubun `GROUP.yaml` (`audience`) ve `BRAND.md` dosyasında açıkça tanımlanır; her ajan yazmadan önce bu profili okuyup birebir uygular.
- kaynak: kullanici-yonergesi
- kanit: studio-varsayilan
- aday: doğrudan-onay
- onay: 2026-12-06
- guncelleme: 2026-12-07
- yerine_gecer: ""
- yerine_gecen: ""
- etiketler: [uslup, yerellestirme, audience]

## R-008
- durum: active
- alan: story
- kural: Hassas tarihî konularda (şiddet, aşırılık, otoriter sembol) YouTube EDSA eğitim bağlamı videonun görüntü ya da sesinde açıkça verilir; başlık ve açıklama tek başına yeterli sayılmaz.
- gerekce: Hassas tarihî içeriklerde YouTube EDSA politika ve bağlam gereksinimini video içinde karşılamak
- kaynak: retro
- kanit: studio-varsayilan
- aday: studio-varsayilan
- olusturma: 2026-11-25
- onay: 2026-12-07
- guncelleme: 2026-12-07
- yerine_gecer: 
- yerine_gecen: 
- etiketler: [senaryo, politika, edsa]

## R-009
- durum: active
- alan: story
- kural: Senaryoda seslendirilecek metin ile kaynak/not satırları ayrı tutulur ("Kaynak:" öneki ayrı satırda); yıllar TTS için okunuş notuyla, ekran metninde rakamla yazılır.
- gerekce: TTS seslendirmesinde kaynak metninin okunmasını ve yıl telaffuz hatalarını önlemek
- kaynak: retro
- kanit: studio-varsayilan
- aday: studio-varsayilan
- olusturma: 2026-11-26
- onay: 2026-12-07
- guncelleme: 2026-12-07
- yerine_gecer: 
- yerine_gecen: 
- etiketler: [senaryo, tts, kaynak]
